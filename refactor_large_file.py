import ast
import os
import re
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Set, Tuple, Any
import shutil

class CodeClusterAnalyzer:
    def __init__(self):
        self.classes = []
        self.functions = []
        self.imports = []
        self.dependencies = defaultdict(set)
        self.clusters = []

    def analyze_file(self, file_path: str) -> None:
        """Analyze a Python file and extract classes, functions, and their dependencies."""
        with open(file_path, 'r', encoding='utf-8') as file:
            content = file.read()

        try:
            tree = ast.parse(content)
            self._extract_elements(tree, file_path)
            self._analyze_dependencies(tree)
        except SyntaxError as e:
            print(f"Syntax error in {file_path}: {e}")

    def _extract_elements(self, tree: ast.AST, file_path: str) -> None:
        """Extract classes and functions from the AST."""
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                class_info = {
                    'name': node.name,
                    'line': node.lineno,
                    'methods': [],
                    'file': file_path,
                    'dependencies': set()
                }

                # Extract methods
                for item in node.body:
                    if isinstance(item, ast.FunctionDef):
                        class_info['methods'].append(item.name)

                self.classes.append(class_info)

            elif isinstance(node, ast.FunctionDef):
                # Only top-level functions (not methods)
                if not any(isinstance(parent, ast.ClassDef) for parent in ast.walk(tree)):
                    function_info = {
                        'name': node.name,
                        'line': node.lineno,
                        'file': file_path,
                        'dependencies': set()
                    }
                    self.functions.append(function_info)

    def _analyze_dependencies(self, tree: ast.AST) -> None:
        """Analyze dependencies between classes and functions."""
        # Track variable assignments and their types
        assignments = {}

        for node in ast.walk(tree):
            # Find assignments
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        # Simple type inference based on function calls
                        if isinstance(node.value, ast.Call):
                            if isinstance(node.value.func, ast.Name):
                                assignments[target.id] = node.value.func.id

            # Find function calls and attribute accesses
            if isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name):
                    caller = self._get_current_context(node)
                    callee = node.func.id
                    if caller and callee:
                        self.dependencies[caller].add(callee)

                elif isinstance(node.func, ast.Attribute):
                    if isinstance(node.func.value, ast.Name):
                        caller = self._get_current_context(node)
                        class_name = node.func.value.id
                        method_name = node.func.attr
                        if caller and class_name:
                            self.dependencies[caller].add(class_name)

    def _get_current_context(self, node: ast.AST) -> str:
        """Get the current function or class context for a node."""
        current = node
        while hasattr(current, 'parent'):
            current = current.parent
            if isinstance(current, ast.FunctionDef):
                # Check if it's a method
                for class_node in self.classes:
                    if current.name in class_node['methods']:
                        return class_node['name']
                return current.name
            elif isinstance(current, ast.ClassDef):
                return current.name
        return None

    def cluster_by_topic(self, max_clusters: int = 4) -> List[Dict[str, Any]]:
        """Cluster code elements by topic using semantic analysis."""
        # Group by common prefixes and suffixes
        clusters = defaultdict(list)

        # First, group classes and functions by name patterns
        all_elements = self.classes + self.functions

        for element in all_elements:
            name = element['name'].lower()

            # Detect topic based on naming patterns
            topic = self._detect_topic(name)
            clusters[topic].append(element)

        # Merge small clusters and split large ones
        final_clusters = self._balance_clusters(clusters, max_clusters)

        return final_clusters

    def _detect_topic(self, name: str) -> str:
        """Detect the topic of a code element based on its name."""
        # Common patterns for different domains
        patterns = {
            'database': ['db', 'database', 'sql', 'query', 'model', 'schema'],
            'api': ['api', 'request', 'response', 'endpoint', 'router'],
            'utils': ['util', 'helper', 'common', 'base', 'abstract'],
            'service': ['service', 'manager', 'handler', 'controller', 'processor'],
            'validation': ['validate', 'validator', 'check', 'verify'],
            'config': ['config', 'setting', 'option', 'parameter']
        }

        for topic, keywords in patterns.items():
            if any(keyword in name for keyword in keywords):
                return topic

        # Check for common suffixes/prefixes
        if name.startswith('get_') or name.startswith('set_') or name.startswith('is_'):
            return 'accessors'
        elif name.endswith('_handler') or name.endswith('_manager'):
            return 'service'
        elif name.endswith('_utils') or name.endswith('_helpers'):
            return 'utils'

        return 'core'

    def _balance_clusters(self, clusters: Dict[str, List], max_clusters: int) -> List[Dict[str, Any]]:
        """Balance clusters to ensure reasonable sizes."""
        # Convert to list and sort by size
        cluster_list = [{'topic': topic, 'elements': elements}
                       for topic, elements in clusters.items()]
        cluster_list.sort(key=lambda x: len(x['elements']), reverse=True)

        # If we have too many clusters, merge small ones
        if len(cluster_list) > max_clusters:
            # Keep the largest clusters
            main_clusters = cluster_list[:max_clusters-1]
            remaining = cluster_list[max_clusters-1:]

            # Merge remaining clusters into "misc"
            misc_elements = []
            for cluster in remaining:
                misc_elements.extend(cluster['elements'])

            if misc_elements:
                main_clusters.append({'topic': 'misc', 'elements': misc_elements})

            return main_clusters

        return cluster_list

    def generate_modules(self, input_file: str, output_dir: str, max_clusters: int = 4) -> None:
        """Generate modular code structure from the analyzed file."""
        # Create output directory
        os.makedirs(output_dir, exist_ok=True)

        # Analyze the file
        self.analyze_file(input_file)

        # Cluster the code
        clusters = self.cluster_by_topic(max_clusters)

        # Read original file content
        with open(input_file, 'r', encoding='utf-8') as file:
            original_lines = file.readlines()

        # Extract imports
        imports = self._extract_imports(original_lines)

        # Generate modules
        main_module_content = []
        module_files = {}

        for i, cluster in enumerate(clusters):
            module_name = f"module_{i+1}_{cluster['topic']}"
            module_content = []

            # Add imports that are needed for this cluster
            module_content.extend(imports)
            module_content.append(f"# {cluster['topic'].upper()} MODULE\n")
            module_content.append('')

            # Extract code for elements in this cluster
            for element in cluster['elements']:
                element_code = self._extract_element_code(element, original_lines)
                module_content.extend(element_code)
                module_content.append('')

            # Write module file
            module_path = os.path.join(output_dir, f"{module_name}.py")
            with open(module_path, 'w', encoding='utf-8') as file:
                file.writelines(module_content)

            module_files[module_name] = cluster['topic']

        # Generate main module
        self._generate_main_module(input_file, output_dir, module_files, original_lines, imports)

        print(f"Refactoring complete! Generated {len(clusters)} modules in '{output_dir}'")

    def _extract_imports(self, lines: List[str]) -> List[str]:
        """Extract import statements from the original file."""
        imports = []
        in_import = False
        import_block = []

        for line in lines:
            stripped = line.strip()
            if stripped.startswith(('import ', 'from ')) or (in_import and stripped):
                import_block.append(line)
                in_import = True
            elif in_import and not stripped:
                imports.extend(import_block)
                imports.append('\n')
                import_block = []
                in_import = False
            elif in_import:
                import_block.append(line)

        if import_block:
            imports.extend(import_block)

        return imports

    def _extract_element_code(self, element: Dict, original_lines: List[str]) -> List[str]:
        """Extract the code for a specific element from the original file."""
        # This is a simplified version - in practice, you'd need more sophisticated parsing
        element_code = []
        in_element = False
        indent_level = 0

        for i, line in enumerate(original_lines, 1):
            if i == element['line']:
                in_element = True
                # Detect initial indentation
                if line.strip():
                    indent_level = len(line) - len(line.lstrip())

            if in_element:
                if line.strip() and not line.startswith(' ' * indent_level) and i > element['line']:
                    # Reached the end of this element
                    break
                element_code.append(line)

        return element_code

    def _generate_main_module(self, input_file: str, output_dir: str,
                            module_files: Dict[str, str], original_lines: List[str],
                            imports: List[str]) -> None:
        """Generate the main module that imports all other modules."""
        main_content = []
        main_content.append("# MAIN MODULE\n")
        main_content.append("# Refactored from: " + os.path.basename(input_file) + "\n")
        main_content.append("\n")

        # Add imports
        main_content.extend(imports)
        main_content.append("\n")

        # Add module imports
        for module_name, topic in module_files.items():
            main_content.append(f"from {module_name} import *  # {topic} functionality\n")

        main_content.append("\n")
        main_content.append("# Main execution code\n")
        main_content.append("if __name__ == \"__main__\":\n")
        main_content.append("    # Add your main execution logic here\n")
        main_content.append("    pass\n")

        # Write main module
        main_path = os.path.join(output_dir, "main.py")
        with open(main_path, 'w', encoding='utf-8') as file:
            file.writelines(main_content)


def refactor_large_file(input_file: str, output_dir: str = "refactored_modules", max_clusters: int = 4):
    """
    Refactor a large Python file into modular components.

    Args:
        input_file (str): Path to the large Python file to refactor
        output_dir (str): Directory where refactored modules will be created
        max_clusters (int): Maximum number of modules to create (default: 4)
    """
    if not os.path.exists(input_file):
        print(f"Error: File '{input_file}' not found.")
        return

    analyzer = CodeClusterAnalyzer()
    analyzer.generate_modules(input_file, output_dir, max_clusters)


# Example usage and test
if __name__ == "__main__":
    test_file=input("Please specify the name of the large file code:")
    if test_file !="":

        with open(test_file, 'w') as f:
            f.write(test_code)

        # Refactor the test file
        refactor_large_file(test_file, "refactored_output", 4)

        # Clean up test file
        #os.remove(test_file)

        print("Demo completed! Check the 'refactored_output' directory for the modularized code.")
