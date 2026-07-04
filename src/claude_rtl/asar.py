"""
asar.py - A pure-Python parser and writer for Electron ASAR archives.
Optimized for memory-efficient streamed rewriting of ASAR archives.
"""

import json
import os
import struct
import tempfile

class AsarError(Exception):
    """Base exception for ASAR errors."""
    pass

def _walk_header(node, current_path, files):
    """Recursively walks the ASAR JSON header to find file entries with offsets."""
    if 'files' in node:
        for name, child in node['files'].items():
            _walk_header(child, current_path + [name], files)
    else:
        if 'offset' in node:
            files.append(('/'.join(current_path), node))

def read_header(asar_file):
    """
    Reads the header metadata from an ASAR file.
    
    Returns:
        tuple: (header_dict, payload_start_offset)
    """
    try:
        u32_four = asar_file.read(4)
        if u32_four != b'\x04\x00\x00\x00':
            raise AsarError("Invalid ASAR header prefix (expected 4)")
            
        header_size = struct.unpack('<I', asar_file.read(4))[0]
        header_json_size = struct.unpack('<I', asar_file.read(4))[0]
        json_size = struct.unpack('<I', asar_file.read(4))[0]
        
        json_data = asar_file.read(json_size)
        header = json.loads(json_data.decode('utf-8'))
        
        payload_start = 8 + header_size
        return header, payload_start
    except Exception as e:
        raise AsarError(f"Failed to read ASAR header: {e}")

def modify_files_in_asar(asar_path, target_modifiers, output_path=None):
    """
    Modifies multiple files inside the ASAR archive in a single pass and writes a new ASAR archive.
    Performs a streamed rewrite to minimize disk and memory usage.
    
    Args:
        asar_path (str): Path to the source ASAR archive.
        target_modifiers (dict): Mapping of relative path (str) to modifier function (callable).
        output_path (str): Path to write the new ASAR file. If None, overwrites atomically.
    """
    if not os.path.exists(asar_path):
        raise AsarError(f"ASAR file not found: {asar_path}")
        
    temp_fd = None
    temp_path = None
    
    try:
        # Open source ASAR
        with open(asar_path, 'rb') as f_in:
            header, payload_start = read_header(f_in)
            
            # Find and collect all files
            files = []
            _walk_header(header, [], files)
            
            # Keep track of original offsets and sizes before rewriting
            original_meta = {}
            for path, node in files:
                original_meta[path] = (int(node['offset']), node['size'])
                
            # Sort files by their original offset to read them sequentially
            files.sort(key=lambda x: original_meta[x[0]][0])
            
            # Read and modify each target file
            new_contents = {}
            for target_file_path, modifier_fn in target_modifiers.items():
                target_node = None
                for path, node in files:
                    if path == target_file_path:
                        target_node = node
                        break
                        
                if not target_node:
                    raise AsarError(f"Target file '{target_file_path}' not found in ASAR archive")
                    
                orig_offset, orig_size = original_meta[target_file_path]
                f_in.seek(payload_start + orig_offset)
                original_content = f_in.read(orig_size)
                
                try:
                    new_contents[target_file_path] = modifier_fn(original_content)
                except Exception as e:
                    raise AsarError(f"Failed to modify target content for '{target_file_path}': {e}")
                    
                # Update target node size in the header structure
                target_node['size'] = len(new_contents[target_file_path])
            
            # Re-calculate offsets for all files
            new_offset = 0
            for path, node in files:
                node['offset'] = str(new_offset)
                new_offset += node['size']
                
            # Serialize the new JSON header
            new_json_data = json.dumps(header, separators=(',', ':')).encode('utf-8')
            new_json_size = len(new_json_data)
            
            # Pad JSON header data to 4-byte boundary
            padding_len = (4 - (new_json_size % 4)) % 4
            new_padded_json_data = new_json_data + b'\x00' * padding_len
            
            # Calculate new Pickle header sizes
            new_header_json_size = len(new_padded_json_data) + 4
            new_header_size = new_header_json_size + 4
            
            # Create a temporary file in the same directory as destination for atomic rename
            dest_dir = os.path.dirname(output_path or asar_path)
            temp_fd, temp_path = tempfile.mkstemp(dir=dest_dir, suffix=".asar.tmp")
            
            with os.fdopen(temp_fd, 'wb') as f_out:
                # Write header
                f_out.write(b'\x04\x00\x00\x00')
                f_out.write(struct.pack('<I', new_header_size))
                f_out.write(struct.pack('<I', new_header_json_size))
                f_out.write(struct.pack('<I', new_json_size))
                f_out.write(new_padded_json_data)
                
                # Copy/Write file payloads
                # Use a buffer to copy files in chunks to keep memory usage low
                buf_size = 1024 * 1024
                for path, node in files:
                    if path in target_modifiers:
                        f_out.write(new_contents[path])
                    else:
                        orig_off, orig_sz = original_meta[path]
                        f_in.seek(payload_start + orig_off)
                        
                        # Copy orig_sz bytes from f_in to f_out
                        bytes_copied = 0
                        while bytes_copied < orig_sz:
                            chunk_sz = min(buf_size, orig_sz - bytes_copied)
                            chunk = f_in.read(chunk_sz)
                            if not chunk:
                                raise AsarError(f"Unexpected EOF while reading file '{path}'")
                            f_out.write(chunk)
                            bytes_copied += len(chunk)
                            
        # Replace atomically
        dest_path = output_path or asar_path
        try:
            orig_mode = os.stat(asar_path).st_mode
            os.chmod(temp_path, orig_mode & 0o7777)
        except Exception:
            try:
                os.chmod(temp_path, 0o644)
            except Exception:
                pass
                
        os.replace(temp_path, dest_path)
        
    except Exception as e:
        # Clean up temporary file if failed
        if temp_path and os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except OSError:
                pass
        if isinstance(e, AsarError):
            raise e
        raise AsarError(f"Error during ASAR patch: {e}")

def modify_file_in_asar(asar_path, target_file_path, modifier_fn, output_path=None):
    """
    Modifies a single file inside the ASAR archive.
    Wrapper around modify_files_in_asar for backward compatibility.
    """
    return modify_files_in_asar(asar_path, {target_file_path: modifier_fn}, output_path)

