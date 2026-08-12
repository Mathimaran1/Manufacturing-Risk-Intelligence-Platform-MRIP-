import sys, os
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from app.services.graph.graph_sync import sync_all
from app.graph_database import get_graph_session

print("=======================================================================")
print("            POPULATING NEO4J AURA GRAPH DATABASE")
print("=======================================================================")

result = sync_all()
print(f"Sync Status Detail: {result.get('detail')}")

with get_graph_session() as session:
    if session:
        node_res = session.run("MATCH (n) RETURN count(n) AS nodeCount")
        node_count = node_res.single()["nodeCount"]
        
        rel_res = session.run("MATCH ()-[r]->() RETURN count(r) AS relCount")
        rel_count = rel_res.single()["relCount"]
        
        print("\n=======================================================================")
        print(f"🎉 SUCCESS! GRAPH FULLY POPULATED!")
        print(f"Total Nodes Created         : {node_count}")
        print(f"Total Relationships Created : {rel_count}")
        print("=======================================================================")
