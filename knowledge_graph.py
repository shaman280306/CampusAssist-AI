import os
import sys
import json
import re

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

DATA_DIR = os.path.join(SCRIPT_DIR, "data")
GRAPH_FILE = os.path.join(DATA_DIR, "knowledge_graph.json")
CHROMA_DIR = os.path.join(SCRIPT_DIR, "chroma_db")


def ensure_data_dir():
    os.makedirs(DATA_DIR, exist_ok=True)


def load_knowledge_graph() -> dict:
    """Loads existing knowledge graph data."""
    ensure_data_dir()
    if os.path.exists(GRAPH_FILE):
        try:
            with open(GRAPH_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"nodes": [], "edges": []}


def save_knowledge_graph(graph: dict):
    """Saves knowledge graph data."""
    ensure_data_dir()
    try:
        with open(GRAPH_FILE, "w", encoding="utf-8") as f:
            json.dump(graph, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"[KnowledgeGraph] Error saving graph: {e}")


def build_knowledge_graph_from_documents(force_rebuild: bool = False) -> dict:
    """
    Extracts academic concepts, modules, regulations, and relationships
    from ChromaDB chunks and constructs an interconnected knowledge network.
    """
    existing = load_knowledge_graph()
    if existing.get("nodes") and not force_rebuild:
        return existing

    import chromadb
    from academic_tools import get_tool_llm

    try:
        client = chromadb.PersistentClient(path=CHROMA_DIR)
        col = client.get_collection("langchain")
        res = col.get(limit=10)
        documents = res.get("documents", [])
        metadatas = res.get("metadatas", [])
    except Exception as e:
        print(f"[KnowledgeGraph] ChromaDB access warning: {e}")
        return {"nodes": [], "edges": []}

    if not documents:
        return {"nodes": [], "edges": []}

    llm = get_tool_llm(temperature=0.1)

    samples = []
    doc_nodes = set()
    for doc_text, meta in zip(documents[:10], metadatas[:10]):
        src = os.path.basename(meta.get("source", "Campus Document"))
        page = meta.get("page", 0)
        page_num = page + 1 if isinstance(page, int) else 1
        samples.append(f"[Document: {src} | Page: {page_num}]\n{doc_text[:500]}")
        doc_nodes.add(src)

    context = "\n\n---\n\n".join(samples)

    prompt = f"""You are a Knowledge Graph extraction engineer for CampusAssist AI.
Analyze the following excerpts from uploaded university documents and identify key academic concepts, subjects, regulations, algorithms, and their relationships.

Return ONLY a valid JSON object matching this schema:
{{
  "nodes": [
    {{
      "id": "unique_string_id",
      "label": "Short concept or regulation name",
      "type": "Concept" | "Subject" | "Regulation" | "Document",
      "description": "1-2 sentence academic explanation",
      "source_doc": "Source document filename",
      "page": 1
    }}
  ],
  "edges": [
    {{
      "source": "id_of_source_node",
      "target": "id_of_target_node",
      "relation": "governed_by" | "part_of" | "explains" | "requires" | "relates_to"
    }}
  ]
}}

Extract between 8 to 20 nodes with realistic academic connections.
Excerpts:
{context}
"""
    try:
        response = llm.invoke(prompt)
        content = response.content.strip()
        if content.startswith("```"):
            content = re.sub(r"^```[a-zA-Z]*\n", "", content)
            content = re.sub(r"```$", "", content).strip()

        graph_data = json.loads(content)
        if isinstance(graph_data, dict) and "nodes" in graph_data:
            # Ensure document root nodes exist
            existing_node_ids = set(n["id"] for n in graph_data["nodes"])
            for doc_name in doc_nodes:
                d_id = f"doc_{doc_name.replace(' ', '_').replace('.', '_')}"
                if d_id not in existing_node_ids:
                    graph_data["nodes"].append({
                        "id": d_id,
                        "label": doc_name,
                        "type": "Document",
                        "description": f"Uploaded university source document: {doc_name}",
                        "source_doc": doc_name,
                        "page": 1
                    })
                    existing_node_ids.add(d_id)

            save_knowledge_graph(graph_data)
            return graph_data
    except Exception as e:
        print(f"[KnowledgeGraph] Graph extraction warning: {e}")

    return existing


def generate_interactive_graph_html(graph_data: dict, theme: str = "dark") -> str:
    """
    Renders an interactive HTML5 Vis.js Network Graph with physics simulation,
    pan, zoom, and node-selection inspectors.
    """
    nodes = graph_data.get("nodes", [])
    edges = graph_data.get("edges", [])

    if not nodes:
        return "<div style='color: #9AA9C1; padding: 20px; text-align: center;'>No graph nodes available. Click 'Rebuild Knowledge Graph' above.</div>"

    is_dark = (theme == "dark")
    bg_color = "#0B132B" if is_dark else "#F8FAFC"
    border_color = "rgba(79, 140, 255, 0.3)" if is_dark else "#E2E8F0"
    text_color = "#F1F5FF" if is_dark else "#0F172A"

    # Color palette by node type
    type_colors = {
        "Document": "#4F8CFF",
        "Subject": "#21D4FD",
        "Concept": "#8B9CFF",
        "Regulation": "#F59E0B"
    }

    vis_nodes = []
    for n in nodes:
        n_type = n.get("type", "Concept")
        color = type_colors.get(n_type, "#4F8CFF")
        vis_nodes.append({
            "id": n["id"],
            "label": n.get("label", n["id"]),
            "title": f"<b>{n.get('label')}</b><br>Type: {n_type}<br>{n.get('description', '')}<br>Source: {n.get('source_doc', '')} (p. {n.get('page', 1)})",
            "color": {
                "background": color,
                "border": "#FFFFFF",
                "highlight": {"background": "#FFFFFF", "border": color}
            },
            "font": {"color": "#FFFFFF" if is_dark else "#0F172A", "size": 13, "face": "Inter"},
            "shape": "dot" if n_type != "Document" else "box",
            "size": 24 if n_type == "Document" else 16
        })

    vis_edges = []
    for e in edges:
        vis_edges.append({
            "from": e["source"],
            "to": e["target"],
            "label": e.get("relation", "relates_to").replace("_", " "),
            "color": {"color": "rgba(139, 156, 255, 0.45)", "highlight": "#21D4FD"},
            "arrows": "to",
            "font": {"color": "#9AA9C1", "size": 10, "align": "middle"}
        })

    nodes_json = json.dumps(vis_nodes)
    edges_json = json.dumps(vis_edges)

    html_code = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8">
        <script type="text/javascript" src="https://unpkg.com/vis-network/standalone/umd/vis-network.min.js"></script>
        <style>
            body {{
                margin: 0;
                padding: 0;
                background-color: {bg_color};
                font-family: 'Inter', sans-serif;
                color: {text_color};
                overflow: hidden;
            }}
            #network {{
                width: 100%;
                height: 520px;
                border: 1px solid {border_color};
                border-radius: 12px;
            }}
            .legend {{
                position: absolute;
                top: 14px;
                left: 14px;
                background: rgba(13, 21, 38, 0.85);
                border: 1px solid {border_color};
                border-radius: 8px;
                padding: 10px 14px;
                font-size: 11px;
                color: #F1F5FF;
                pointer-events: none;
            }}
            .legend-dot {{
                display: inline-block;
                width: 10px;
                height: 10px;
                border-radius: 50%;
                margin-right: 6px;
            }}
        </style>
    </head>
    <body>
        <div id="network"></div>
        <div class="legend">
            <div><span class="legend-dot" style="background: #4F8CFF;"></span> Document Root</div>
            <div><span class="legend-dot" style="background: #21D4FD;"></span> Subject / Module</div>
            <div><span class="legend-dot" style="background: #8B9CFF;"></span> Academic Concept</div>
            <div><span class="legend-dot" style="background: #F59E0B;"></span> Regulation / Formula</div>
        </div>

        <script type="text/javascript">
            var container = document.getElementById('network');
            var data = {{
                nodes: new vis.DataSet({nodes_json}),
                edges: new vis.DataSet({edges_json})
            }};
            var options = {{
                nodes: {{
                    shadow: true
                }},
                edges: {{
                    smooth: {{ type: 'cubicBezier', forceDirection: 'none', roundness: 0.15 }}
                }},
                physics: {{
                    stabilization: false,
                    barnesHut: {{
                        gravitationalConstant: -3000,
                        springLength: 120,
                        springConstant: 0.04
                    }}
                }},
                interaction: {{
                    hover: true,
                    tooltipDelay: 100,
                    zoomView: true
                }}
            }};
            var network = new vis.Network(container, data, options);
        </script>
    </body>
    </html>
    """
    return html_code
