import pytest
from app.parsing.tree_sitter_parser import TreeSitterParser
from app.parsing.language_registry import detect_language_from_path, is_language_supported


def test_language_registry_detection():
    assert detect_language_from_path("main.py") == "python"
    assert detect_language_from_path("src/app.jsx") == "javascript"
    assert detect_language_from_path("types.ts") == "typescript"
    assert detect_language_from_path("Component.tsx") == "tsx"
    assert detect_language_from_path("Main.java") == "java"
    assert detect_language_from_path("schema.sql") == "sql"
    assert detect_language_from_path("unknown.xyz") is None
    assert is_language_supported("python") is True
    assert is_language_supported("rust") is False


def test_python_symbol_extraction():
    code = """import os
from datetime import datetime

@login_required
@validate_input
def process_order(order_id: int):
    '''Processes a user order.'''
    return True

async def fetch_remote_data():
    return None

class DatabaseRepository:
    def __init__(self, dsn: str):
        self.dsn = dsn

    def query_records(self, limit: int = 10):
        pass
"""
    result = TreeSitterParser.parse_source_code(code, "repo.py", "python")
    assert result.parse_status == "PARSED"
    assert len(result.symbols) == 5

    names_and_types = {s.name: (s.symbol_type, s.parent_symbol) for s in result.symbols}
    assert names_and_types["process_order"] == ("function", None)
    assert names_and_types["fetch_remote_data"] == ("async_function", None)
    assert names_and_types["DatabaseRepository"] == ("class", None)
    assert names_and_types["__init__"] == ("method", "DatabaseRepository")
    assert names_and_types["query_records"] == ("method", "DatabaseRepository")

    # Verify line numbers (1-based inclusive)
    proc_order = next(s for s in result.symbols if s.name == "process_order")
    assert proc_order.start_line == 4
    assert proc_order.end_line == 8


def test_javascript_symbol_extraction():
    code = """import express from 'express';

function calculateTax(amount) {
    return amount * 0.15;
}

const formatCurrency = (val) => {
    return `$${val}`;
};

class PaymentGateway {
    processPayment(token) {
        return true;
    }
}
"""
    result = TreeSitterParser.parse_source_code(code, "payment.js", "javascript")
    assert result.parse_status == "PARSED"
    names = [s.name for s in result.symbols]
    assert "calculateTax" in names
    assert "formatCurrency" in names
    assert "PaymentGateway" in names
    assert "processPayment" in names

    method = next(s for s in result.symbols if s.name == "processPayment")
    assert method.parent_symbol == "PaymentGateway"


def test_typescript_symbol_extraction():
    code = """export interface UserProfile {
    id: string;
    email: string;
}

export type UserRole = 'ADMIN' | 'DEV' | 'GUEST';

export enum AccountStatus {
    ACTIVE = 1,
    SUSPENDED = 2,
}

export class ProfileService {
    public getProfile(id: string): UserProfile {
        return { id, email: 'test@demo.com' };
    }
}
"""
    result = TreeSitterParser.parse_source_code(code, "profile.ts", "typescript")
    assert result.parse_status == "PARSED"
    types_map = {s.name: s.symbol_type for s in result.symbols}
    assert types_map["UserProfile"] == "interface"
    assert types_map["UserRole"] == "type_alias"
    assert types_map["AccountStatus"] == "enum"
    assert types_map["ProfileService"] == "class"
    assert types_map["getProfile"] == "method"


def test_java_symbol_extraction():
    code = """package com.codementor.service;

import java.util.List;

public class OrderService {
    private String apiKey;

    public OrderService(String apiKey) {
        this.apiKey = apiKey;
    }

    public List<String> listOrders() {
        return null;
    }
}

public interface OrderNotifier {
    void notifyUser(String message);
}
"""
    result = TreeSitterParser.parse_source_code(code, "OrderService.java", "java")
    assert result.parse_status == "PARSED"
    name_types = [(s.name, s.symbol_type) for s in result.symbols]
    assert ("OrderService", "class") in name_types
    assert ("OrderService", "constructor") in name_types
    assert ("OrderNotifier", "interface") in name_types
    assert ("listOrders", "method") in name_types


def test_sql_symbol_extraction():
    code = """-- DDL Script
CREATE TABLE customers (
    id INT PRIMARY KEY,
    name VARCHAR(100) NOT NULL
);

CREATE VIEW active_customers AS
SELECT * FROM customers WHERE id > 0;

SELECT id, name FROM customers;
"""
    result = TreeSitterParser.parse_source_code(code, "schema.sql", "sql")
    assert result.parse_status == "PARSED"
    assert len(result.symbols) >= 2
    types = [s.symbol_type for s in result.symbols]
    assert "sql_table" in types or "sql_statement" in types


def test_syntax_error_handling():
    # Incomplete / broken python file
    malformed_code = "def broken_function(\n    if x == :\n"
    result = TreeSitterParser.parse_source_code(malformed_code, "broken.py", "python")
    assert result.has_syntax_errors is True
    # Does not crash or raise unhandled exceptions
    assert result.parse_status in ("PARTIAL_ERROR", "FAILED")


def test_empty_and_unsupported_file():
    empty_res = TreeSitterParser.parse_source_code("", "empty.py", "python")
    assert len(empty_res.symbols) == 0

    unsupported_res = TreeSitterParser.parse_source_code("fn main() {}", "main.rs", "rust")
    assert unsupported_res.parse_status == "UNSUPPORTED"
