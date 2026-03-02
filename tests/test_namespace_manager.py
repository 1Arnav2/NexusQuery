"""tests/test_namespace_manager.py — Unit tests for NamespaceManager."""

import json
import pytest
from pathlib import Path
from nexusquery.core.namespace_manager import NamespaceManager


@pytest.fixture
def tmp_manager(tmp_path):
    return NamespaceManager(persist_path=tmp_path)


def test_create_and_load(tmp_manager):
    config = tmp_manager.create_namespace(
        domain_id="test_domain",
        persona="Test Persona",
        response_format="concise",
    )
    assert config["domain_id"] == "test_domain"
    assert config["persona"] == "Test Persona"

    loaded = tmp_manager.load_namespace("test_domain")
    assert loaded["domain_id"] == "test_domain"


def test_duplicate_raises(tmp_manager):
    tmp_manager.create_namespace("a", "P1", "concise")
    with pytest.raises(ValueError):
        tmp_manager.create_namespace("a", "P2", "detailed")


def test_list_namespaces(tmp_manager):
    tmp_manager.create_namespace("ns1", "P1", "concise")
    tmp_manager.create_namespace("ns2", "P2", "detailed")
    nsl = tmp_manager.list_namespaces()
    ids = [n["domain_id"] for n in nsl]
    assert "ns1" in ids
    assert "ns2" in ids


def test_delete(tmp_manager):
    tmp_manager.create_namespace("del_me", "P", "concise")
    assert tmp_manager.namespace_exists("del_me")
    tmp_manager.delete_namespace("del_me")
    assert not tmp_manager.namespace_exists("del_me")


def test_load_missing_raises(tmp_manager):
    with pytest.raises(FileNotFoundError):
        tmp_manager.load_namespace("does_not_exist")


def test_update_document_count(tmp_manager):
    tmp_manager.create_namespace("count_ns", "P", "concise")
    tmp_manager.update_document_count("count_ns", delta=5)
    loaded = tmp_manager.load_namespace("count_ns")
    assert loaded["document_count"] == 5
