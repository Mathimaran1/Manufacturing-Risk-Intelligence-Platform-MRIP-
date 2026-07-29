"""
==============================================================================
Test Neo4j Aura Cloud Database Connectivity and Cypher Graph Queries.
==============================================================================
"""
import sys, os
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from app.config import get_settings
from app.services.risk.neo4j_graph_service import verify_neo4j_connection, get_neo4j_driver

settings = get_settings()

print("=======================================================================")
print("             NEO4J AURA CLOUD DATABASE CONNECTION TEST")
print("=======================================================================")
print(f"NEO4J_ENABLED  : {settings.NEO4J_ENABLED}")
print(f"NEO4J_URI      : {settings.NEO4J_URI}")
print(f"NEO4J_USER     : {settings.NEO4J_USER}")
print(f"NEO4J_DATABASE : {settings.NEO4J_DATABASE}")
print(f"NEO4J_PASSWORD : {'[SET]' if settings.NEO4J_PASSWORD else '[NOT SET]'}")

status = verify_neo4j_connection()
print(f"\nConnection Status : {status.get('status')}")
print(f"Message           : {status.get('message')}")
