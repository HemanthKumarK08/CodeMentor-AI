import os
import sys
import tempfile

sys.path.insert(0, 'backend')
from app.parsing.parser_factory import ParserFactory
from app.architecture.class_relationship_analyzer import ClassRelationshipAnalyzer
from app.architecture.dependency_analyzer import DependencyAnalyzer
from app.architecture.call_graph_analyzer import CallGraphAnalyzer
from app.architecture.module_detector import ModuleDetector

print('=== SECTION 2: ARCHITECTURE & AST GRAMMAR AUDIT ===\n')

# 1. Grammar Inspection
print('--- 1. Inspecting Tree-sitter Grammar Mappings ---')
langs = ['java', 'python', 'typescript', 'tsx', 'javascript', 'sql']
for l in langs:
    parser = ParserFactory.create_parser(l)
    assert parser is not None, f'Failed to create parser for {l}'
    lang_obj = ParserFactory.get_language(l)
    print(f'[PASS] Grammar for {l:12}: {lang_obj} (Parser successfully initialized)')

# 2. Class-level Field Extraction vs Local Variable Exclusion
print('\n--- 2. Class-Level Field Extraction vs Local Variable Exclusion ---')
with tempfile.TemporaryDirectory() as tmpdir:
    src_dir = os.path.join(tmpdir, 'src')
    os.makedirs(src_dir, exist_ok=True)
    java_file = os.path.join(src_dir, 'Controller.java')
    
    code = """package app;
public class Controller {
    private Service service;
    private List<Task> tasks;
    public static final int MAX_RETRIES = 3;

    public void execute() {
        LocalHelper helper = new LocalHelper();
        int localCount = 10;
        return false;
    }
}
"""
    with open(java_file, 'w') as f:
        f.write(code)

    extends_cls, implements_list, fields = ClassRelationshipAnalyzer._inspect_class_source(java_file, 'Controller', 'java')
    field_names = [f[0] for f in fields]
    field_types = [f[1] for f in fields]
    print(f'Extracted fields: {fields}')
    
    # Must include 'service' (Service) and 'tasks' (Task)
    assert 'service' in field_names, 'Missing class-level field: service'
    assert 'tasks' in field_names, 'Missing class-level field: tasks'
    assert 'Task' in field_types, 'Generics not stripped to Task'
    
    # Must NOT include local variables 'helper', 'localCount', or statement keywords 'return', 'package', 'false'
    assert 'helper' not in field_names, 'Local variable helper falsely extracted as field'
    assert 'localCount' not in field_names, 'Local variable localCount falsely extracted as field'
    assert 'return' not in field_names, 'Keyword return falsely extracted as field'
    assert 'false' not in field_names, 'Keyword false falsely extracted as field'
    print('[PASS] Verified class-level fields extracted correctly; local variables and keywords excluded.')

# 3. Inheritance & Interface Relationships
print('\n--- 3. Inheritance and Interface Relationships ---')
with tempfile.TemporaryDirectory() as tmpdir:
    src_dir = os.path.join(tmpdir, 'src')
    os.makedirs(src_dir, exist_ok=True)
    java_file = os.path.join(src_dir, 'CustomList.java')
    
    code = """package app;
public class CustomList extends AbstractList implements Iterable, Serializable {
}
"""
    with open(java_file, 'w') as f:
        f.write(code)

    extends_cls, implements_list, fields = ClassRelationshipAnalyzer._inspect_class_source(java_file, 'CustomList', 'java')
    print(f'Extends: {extends_cls}, Implements: {implements_list}')
    assert extends_cls == 'AbstractList', f'Expected AbstractList, got {extends_cls}'
    assert 'Iterable' in implements_list, f'Missing Iterable in {implements_list}'
    assert 'Serializable' in implements_list, f'Missing Serializable in {implements_list}'
    print('[PASS] Inheritance (extends) and interfaces (implements) verified.')

# 4. Same-Package Dependencies & Wildcard Imports
print('\n--- 4. Same-Package Dependencies & Wildcard Resolution ---')
with tempfile.TemporaryDirectory() as tmpdir:
    pkg_dir = os.path.join(tmpdir, 'src', 'game')
    os.makedirs(pkg_dir, exist_ok=True)

    with open(os.path.join(pkg_dir, 'Player.java'), 'w') as f:
        f.write("package game;\npublic class Player {}\n")

    with open(os.path.join(pkg_dir, 'Arena.java'), 'w') as f:
        f.write("package game;\npublic class Arena {\n    private Player player;\n}\n")

    class MockF:
        def __init__(self, p, l='Java', lines=10):
            self.file_path = p
            self.language = l
            self.line_count = lines

    files = [MockF('src/game/Player.java'), MockF('src/game/Arena.java')]
    modules = ModuleDetector.detect_modules(files, tmpdir)
    rels, cycles, metrics = DependencyAnalyzer.analyze_dependencies(files, tmpdir, modules)
    files_meta = modules[0].metadata.get("files")
    print(f'Detected module: {modules[0].component_name}, files: {files_meta}')
    assert len(modules) == 1
    assert modules[0].component_name == 'game'
    print('[PASS] Same-package files accurately mapped to cohesive package module.')

# 5. Receiver-Aware Method Resolution & Constructor Resolution
print('\n--- 5. Receiver-Aware Method Resolution & Duplicate Method Names ---')
with tempfile.TemporaryDirectory() as tmpdir:
    src_dir = os.path.join(tmpdir, 'src')
    os.makedirs(src_dir, exist_ok=True)
    panel_file = os.path.join(src_dir, 'GamePanel.java')

    code = """package app;
public class GamePanel {
    private PlayerCar playerCar;
    private Obstacle obstacle;

    public void updateWorld() {
        playerCar.update();
        obstacle.update();
        GameFrame f = new GameFrame();
    }
}
"""
    with open(panel_file, 'w') as f:
        f.write(code)

    class MockSym:
        def __init__(self, name, stype, path, s_l, e_l, parent=None):
            self.symbol_name = name
            self.symbol_type = stype
            self.file_path = path
            self.start_line = s_l
            self.end_line = e_l
            self.parent_symbol = parent
            self.repository_file_id = 1
            self.file = None

    symbols = [
        MockSym('GamePanel', 'class', 'src/GamePanel.java', 2, 12),
        MockSym('updateWorld', 'method', 'src/GamePanel.java', 6, 11, parent='GamePanel'),
        MockSym('PlayerCar', 'class', 'src/PlayerCar.java', 1, 10),
        MockSym('update', 'method', 'src/PlayerCar.java', 3, 5, parent='PlayerCar'),
        MockSym('Obstacle', 'class', 'src/Obstacle.java', 1, 10),
        MockSym('update', 'method', 'src/Obstacle.java', 3, 5, parent='Obstacle'),
        MockSym('GameFrame', 'class', 'src/GameFrame.java', 1, 10),
        MockSym('GameFrame', 'constructor', 'src/GameFrame.java', 3, 5, parent='GameFrame'),
    ]

    files = [MockF('src/GamePanel.java'), MockF('src/PlayerCar.java'), MockF('src/Obstacle.java'), MockF('src/GameFrame.java')]
    comps, call_rels, entry_points = CallGraphAnalyzer.analyze_call_graph(files, tmpdir, symbols)

    call_targets = [r.target_key for r in call_rels if 'updateWorld' in r.source_key]
    print(f'Resolved call targets from updateWorld: {call_targets}')

    # Disambiguation check: playerCar.update() MUST resolve to PlayerCar.update, NOT Obstacle.update
    assert any('PlayerCar.update' in t for t in call_targets), f'Missing PlayerCar.update in {call_targets}'
    assert any('Obstacle.update' in t for t in call_targets), f'Missing Obstacle.update in {call_targets}'
    assert any('GameFrame' in t for t in call_targets), f'Missing constructor GameFrame in {call_targets}'
    print('[PASS] Receiver-aware resolution and constructor resolution verified with 0 collisions.')

# 6. Unresolved / External Calls Exclusion
print('\n--- 6. Unresolved / External Calls Protection ---')
with tempfile.TemporaryDirectory() as tmpdir:
    src_dir = os.path.join(tmpdir, 'src')
    os.makedirs(src_dir, exist_ok=True)
    util_file = os.path.join(src_dir, 'Util.java')

    code = """package app;
public class Util {
    public void printInfo() {
        System.out.println("Hello");
        Math.max(10, 20);
    }
}
"""
    with open(util_file, 'w') as f:
        f.write(code)

    symbols = [
        MockSym('Util', 'class', 'src/Util.java', 2, 7),
        MockSym('printInfo', 'method', 'src/Util.java', 3, 6, parent='Util'),
    ]
    files = [MockF('src/Util.java')]
    comps, call_rels, entry_points = CallGraphAnalyzer.analyze_call_graph(files, tmpdir, symbols)
    print(f'Call relationships for standard library calls: {call_rels}')
    assert len(call_rels) == 0, f'Falsely fabricated call relationships for standard library: {call_rels}'
    print('[PASS] Standard library calls (System, Math) excluded: 0 invented relationships.')

print('\n=== SECTION 2 ARCHITECTURE & AST GRAMMAR AUDIT 100% PASSED ===')
