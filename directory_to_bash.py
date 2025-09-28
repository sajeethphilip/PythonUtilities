#!/usr/bin/env python3
"""
Script to recursively convert files with specified extensions into a single bash script
that can extract them back to their original directory structure.
"""

import os
import argparse
import stat
import base64

def should_include_file(filepath, extensions):
    """Check if file should be included based on extension."""
    return any(filepath.lower().endswith(ext.lower()) for ext in extensions)

def escape_heredoc_content(content):
    """Escape content for bash heredoc to prevent premature termination."""
    # Replace any EO\F markers that might appear in the content
    escaped = content.replace('EO\F', 'EO\\F')
    return escaped

def create_bash_script(source_dir, output_file, extensions, exclude_dirs=None):
    """
    Create a bash script that can recreate the directory structure and files.
    """
    if exclude_dirs is None:
        exclude_dirs = ['.git', '__pycache__', '.vscode', '.idea', 'node_modules']

    extensions = [ext if ext.startswith('.') else f'.{ext}' for ext in extensions]

    # Define which extensions should be treated as binary
    binary_extensions = ['.pdf', '.png', '.jpg', '.jpeg', '.gif', '.zip', '.exe', '.bin']

    with open(output_file, 'w', encoding='utf-8') as bash_file:
        # Write bash script header
        bash_file.write("#!/bin/bash\n")
        bash_file.write("# Auto-generated file extractor script\n")
        bash_file.write("# Created by directory_to_bash.py\n")
        bash_file.write("# Usage: ./extract_files.sh\n\n")
        bash_file.write("set -e  # Exit on any error\n\n")
        bash_file.write("echo 'Starting file extraction...'\n\n")

        file_count = 0
        dir_count = 0
        created_dirs = set()

        # Walk through directory tree
        for root, dirs, files in os.walk(source_dir):
            # Remove excluded directories from traversal
            dirs[:] = [d for d in dirs if d not in exclude_dirs]

            for file in files:
                filepath = os.path.join(root, file)
                relative_path = os.path.relpath(filepath, source_dir)

                if should_include_file(filepath, extensions):
                    # Create directory structure in bash script
                    relative_dir = os.path.dirname(relative_path)
                    if relative_dir and relative_dir not in created_dirs:
                        bash_file.write(f"# Create directory: {relative_dir}\n")
                        bash_file.write(f"mkdir -p \"{relative_dir}\"\n")
                        created_dirs.add(relative_dir)
                        dir_count += 1

                    # Check if file is binary
                    is_binary = any(filepath.lower().endswith(ext.lower()) for ext in binary_extensions)

                    if is_binary:
                        # Handle binary files with base64 encoding
                        try:
                            with open(filepath, 'rb') as f:
                                binary_content = f.read()
                            encoded_content = base64.b64encode(binary_content).decode('utf-8')

                            bash_file.write(f"\n# Recreate binary file: {relative_path}\n")
                            bash_file.write(f"base64 -d > \"{relative_path}\" << 'BINARY_EO\F'\n")
                            bash_file.write(encoded_content)
                            bash_file.write("\nBINARY_EO\F\n")

                        except Exception as e:
                            print(f"Warning: Could not read binary file {filepath}: {e}, skipping...")
                            continue

                    else:
                        # Handle text files as before
                        try:
                            with open(filepath, 'r', encoding='utf-8') as f:
                                content = f.read()
                        except UnicodeDecodeError:
                            try:
                                with open(filepath, 'r', encoding='latin-1') as f:
                                    content = f.read()
                            except:
                                print(f"Warning: Could not read {filepath} as text, skipping...")
                                continue

                        # Write file recreation command
                        bash_file.write(f"\n# Recreate file: {relative_path}\n")
                        bash_file.write(f"cat > \"{relative_path}\" << 'FILE_EO\F'\n")
                        bash_file.write(escape_heredoc_content(content))
                        bash_file.write("\nFILE_EO\F\n")

                    # Preserve file permissions if executable
                    st = os.stat(filepath)
                    if st.st_mode & stat.S_IEXEC:
                        bash_file.write(f"chmod +x \"{relative_path}\"\n")

                    file_count += 1
                    print(f"Added: {relative_path}")

        # Write footer with summary
        bash_file.write(f"\n# Extraction completed successfully!\n")
        bash_file.write(f"echo 'Extraction completed: {file_count} files in {dir_count} directories created.'\n")
        bash_file.write(f"echo 'Original directory structure has been restored.'\n")

    # Make the bash script executable
    st = os.stat(output_file)
    os.chmod(output_file, st.st_mode | stat.S_IEXEC)

    print(f"\nBash script created: {output_file}")
    print(f"Total files included: {file_count}")
    print(f"Total directories created: {dir_count}")

def main():
    parser = argparse.ArgumentParser(
        description='Convert directory structure with specified file types into a single bash script'
    )
    parser.add_argument('source_dir', help='Source directory to convert')
    parser.add_argument('-o', '--output', default='extract_files.sh',
                       help='Output bash script filename (default: extract_files.sh)')
    parser.add_argument('-e', '--extensions', nargs='+', default=['.py'],
                       help='File extensions to include (default: .py)')
    parser.add_argument('--exclude-dirs', nargs='+',
                       default=['.git', '__pycache__', '.vscode', '.idea', 'node_modules'],
                       help='Directories to exclude from processing')

    args = parser.parse_args()

    if not os.path.isdir(args.source_dir):
        print(f"Error: Source directory '{args.source_dir}' does not exist!")
        return 1

    try:
        create_bash_script(
            source_dir=args.source_dir,
            output_file=args.output,
            extensions=args.extensions,
            exclude_dirs=args.exclude_dirs
        )
        print(f"\nDone! Run './{args.output}' to extract the files.")
        return 0
    except Exception as e:
        print(f"Error: {e}")
        return 1

if __name__ == "__main__":
    print("="*60)
    print(f" Usage Examples:")
    print(f"# Convert all .py files in current directory to extract_files.sh :python3 directory_to_bash.py . -e .py")
    print("# Convert .py and .txt files to custom script name :python3 directory_to_bash.py /path/to/project -e .py .txt .md -o my_script.sh")
    print("# Convert only specific extensions with custom exclude directories: python3 directory_to_bash.py . -e .py .js .html --exclude-dirs temp logs")
    print("="*60)
    exit(main())


