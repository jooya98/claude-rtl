import unittest
import os
import json
import struct
import tempfile
import shutil
from src.claude_rtl.asar import modify_file_in_asar, read_header, AsarError

class TestAsarStreamedRewrite(unittest.TestCase):
    def setUp(self):
        # Create a temporary directory for tests
        self.test_dir = tempfile.mkdtemp()
        self.mock_asar = os.path.join(self.test_dir, "mock_app.asar")
        self.output_asar = os.path.join(self.test_dir, "mock_app_patched.asar")
        
        # Build a valid mock ASAR header and payload
        # Files structure:
        # - file_a.txt: "hello alpha"
        # - sub/file_b.js: "console.log('beta')"
        # - sub/file_c.txt: "gamma text here"
        
        file_a_content = b"hello alpha"
        file_b_content = b"console.log('beta')"
        file_c_content = b"gamma text here"
        
        header = {
            "files": {
                "file_a.txt": {
                    "size": len(file_a_content),
                    "offset": "0"
                },
                "sub": {
                    "files": {
                        "file_b.js": {
                            "size": len(file_b_content),
                            "offset": str(len(file_a_content))
                        },
                        "file_c.txt": {
                            "size": len(file_c_content),
                            "offset": str(len(file_a_content) + len(file_b_content))
                        }
                    }
                }
            }
        }
        
        # Serialize header
        json_data = json.dumps(header, separators=(',', ':')).encode('utf-8')
        json_size = len(json_data)
        
        # Pad JSON data
        padding_len = (4 - (json_size % 4)) % 4
        padded_json_data = json_data + b'\x00' * padding_len
        
        header_json_size = len(padded_json_data) + 4
        header_size = header_json_size + 4
        
        # Write mock ASAR
        with open(self.mock_asar, 'wb') as f:
            f.write(b'\x04\x00\x00\x00')
            f.write(struct.pack('<I', header_size))
            f.write(struct.pack('<I', header_json_size))
            f.write(struct.pack('<I', json_size))
            f.write(padded_json_data)
            f.write(file_a_content)
            f.write(file_b_content)
            f.write(file_c_content)

    def tearDown(self):
        # Clean up temporary directory
        shutil.rmtree(self.test_dir)

    def test_read_header(self):
        with open(self.mock_asar, 'rb') as f:
            header, payload_start = read_header(f)
            self.assertIn('file_a.txt', header['files'])
            self.assertIn('sub', header['files'])
            self.assertEqual(header['files']['file_a.txt']['size'], 11)

    def test_modify_file_in_asar(self):
        # We append code to sub/file_b.js
        append_str = "\n// patched!\n"
        
        modify_file_in_asar(
            self.mock_asar,
            "sub/file_b.js",
            lambda orig: orig + append_str.encode('utf-8'),
            self.output_asar
        )
        
        # Verify output exists
        self.assertTrue(os.path.exists(self.output_asar))
        
        # Read the patched ASAR and verify contents
        with open(self.output_asar, 'rb') as f:
            header, payload_start = read_header(f)
            
            # Verify file entries exist
            self.assertIn('file_a.txt', header['files'])
            self.assertIn('file_b.js', header['files']['sub']['files'])
            self.assertIn('file_c.txt', header['files']['sub']['files'])
            
            # Verify sizes are correct
            self.assertEqual(header['files']['file_a.txt']['size'], 11)
            # original size was 19 + append_str length (13) = 32
            self.assertEqual(header['files']['sub']['files']['file_b.js']['size'], 32)
            self.assertEqual(header['files']['sub']['files']['file_c.txt']['size'], 15)
            
            # Read and verify content of all files
            # File A (should be unchanged)
            offset_a = int(header['files']['file_a.txt']['offset'])
            f.seek(payload_start + offset_a)
            self.assertEqual(f.read(header['files']['file_a.txt']['size']), b"hello alpha")
            
            # File B (should be modified)
            offset_b = int(header['files']['sub']['files']['file_b.js']['offset'])
            f.seek(payload_start + offset_b)
            self.assertEqual(
                f.read(header['files']['sub']['files']['file_b.js']['size']),
                b"console.log('beta')\n// patched!\n"
            )
            
            # File C (should be unchanged, but offset shifted!)
            offset_c = int(header['files']['sub']['files']['file_c.txt']['offset'])
            self.assertEqual(offset_c, 11 + 32) # size of A + size of B
            f.seek(payload_start + offset_c)
            self.assertEqual(f.read(header['files']['sub']['files']['file_c.txt']['size']), b"gamma text here")

    def test_modify_files_in_asar(self):
        from src.claude_rtl.asar import modify_files_in_asar
        
        # Modify file_a.txt and sub/file_c.txt at once
        append_a = b" modified"
        append_c = b" update"
        
        modify_files_in_asar(
            self.mock_asar,
            {
                "file_a.txt": lambda orig: orig + append_a,
                "sub/file_c.txt": lambda orig: orig + append_c
            },
            self.output_asar
        )
        
        self.assertTrue(os.path.exists(self.output_asar))
        
        with open(self.output_asar, 'rb') as f:
            header, payload_start = read_header(f)
            
            # Sizes: File A: 11 + 9 = 20, File B: 19 (unchanged), File C: 15 + 7 = 22
            self.assertEqual(header['files']['file_a.txt']['size'], 20)
            self.assertEqual(header['files']['sub']['files']['file_b.js']['size'], 19)
            self.assertEqual(header['files']['sub']['files']['file_c.txt']['size'], 22)
            
            # Content checks
            offset_a = int(header['files']['file_a.txt']['offset'])
            f.seek(payload_start + offset_a)
            self.assertEqual(f.read(20), b"hello alpha modified")
            
            offset_b = int(header['files']['sub']['files']['file_b.js']['offset'])
            self.assertEqual(offset_b, 20)
            f.seek(payload_start + offset_b)
            self.assertEqual(f.read(19), b"console.log('beta')")
            
            offset_c = int(header['files']['sub']['files']['file_c.txt']['offset'])
            self.assertEqual(offset_c, 20 + 19)
            f.seek(payload_start + offset_c)
            self.assertEqual(f.read(22), b"gamma text here update")

if __name__ == '__main__':
    unittest.main()

