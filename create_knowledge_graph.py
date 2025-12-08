"""
Knowledge Graph Generator
Creates network graph of sensor relationships, equipment hierarchy, and problem signatures
"""
import networkx as nx
import yaml
import json
import pandas as pd
from pathlib import Path
import sys

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent))

from knowledge.tag_registry import TagRegistry


def create_knowledge_graph(config_dir, output_dir):
    """
    Create comprehensive knowledge graph with nodes and relationships

    Args:
        config_dir: Configuration directory path
        output_dir: Output directory for graph files
    """
    print("=" * 70)
    print("Knowledge Graph Generator")
    print("=" * 70)

    # Initialize graph
    G = nx.DiGraph()

    # Load configurations
    config_dir = Path(config_dir)
    output_dir = Path(output_dir)
    output_dir.mkdir(exist_ok=True)

    # Load tag registry
    tag_registry = TagRegistry.from_yaml(str(config_dir / 'tags.yaml'))

    # Load equipment config
    with open(config_dir / 'equipment.yaml') as f:
        equipment_config = yaml.safe_load(f)

    # Load problems config
    with open(config_dir / 'problems.yaml') as f:
        problems_config = yaml.safe_load(f)

    print("\nBuilding knowledge graph...")
    print(f"  Tags: {len(tag_registry)}")
    print(f"  Problems: {len(problems_config['problems'])}")

    # 1. Add tag nodes
    print("\nAdding tag nodes...")
    for tag_id, tag in tag_registry.tags.items():
        G.add_node(tag_id,
                  type='tag',
                  name=tag.name,
                  description=tag.description,
                  unit=tag.unit,
                  equipment=tag.equipment,
                  min_val=tag.min_val,
                  max_val=tag.max_val,
                  normal_range=str(tag.normal_range),  # Convert to string for GraphML compatibility
                  tag_type=tag.type)

    # 2. Add equipment nodes from tag equipment field
    print("Adding equipment nodes...")
    equipment_set = set()
    for tag in tag_registry.tags.values():
        if tag.equipment not in equipment_set:
            G.add_node(tag.equipment,
                      type='equipment',
                      name=tag.equipment.replace('_', ' '))
            equipment_set.add(tag.equipment)

    # 3. Add has_sensor relationships
    print("Adding equipment → tag relationships...")
    for tag_id, tag in tag_registry.tags.items():
        G.add_edge(tag.equipment, tag_id,
                  relationship='has_sensor',
                  description=f'{tag.equipment} has sensor {tag_id}')

    # 4. Add causal relationships (influences)
    print("Adding causal relationships...")
    dependencies = equipment_config.get('dependencies', {})
    for tag_id, deps in dependencies.items():
        # Influenced by relationships
        for influencer in deps.get('influenced_by', []):
            G.add_edge(influencer, tag_id,
                      relationship='influences',
                      description=f'{influencer} influences {tag_id}')

        # Influences relationships
        for influenced in deps.get('influences', []):
            G.add_edge(tag_id, influenced,
                      relationship='influences',
                      description=f'{tag_id} influences {influenced}')

    # 5. Add problem nodes and relationships
    print("Adding problem nodes and signatures...")
    for problem in problems_config['problems']:
        problem_id = problem['id']
        G.add_node(problem_id,
                  type='problem',
                  name=problem['name'],
                  description=problem['description'],
                  severity=problem['severity'])

        # Add problem → tag relationships
        for effect in problem.get('effects', []):
            tag = effect['tag']
            effect_type = effect['type']

            G.add_edge(problem_id, tag,
                      relationship='affects',
                      effect_type=effect_type,
                      description=f'{problem["name"]} affects {tag}')

    # 6. Add unit/line hierarchy
    print("Adding plant hierarchy...")
    G.add_node('Plant', type='plant', name='Polymer Plant')
    G.add_node('Unit_100', type='unit', name='Polymerization Unit 100')
    G.add_node('Line_A', type='line', name='Production Line A')

    G.add_edge('Plant', 'Unit_100', relationship='contains')
    G.add_edge('Unit_100', 'Line_A', relationship='contains')

    # Link equipment to line
    for equip in equipment_set:
        G.add_edge('Line_A', equip, relationship='has_equipment')

    # Statistics
    print("\n" + "=" * 70)
    print("Knowledge Graph Statistics")
    print("=" * 70)
    print(f"Total nodes: {G.number_of_nodes()}")
    print(f"Total edges: {G.number_of_edges()}")
    print(f"\nNode types:")
    node_types = {}
    for node, data in G.nodes(data=True):
        node_type = data.get('type', 'unknown')
        node_types[node_type] = node_types.get(node_type, 0) + 1
    for ntype, count in sorted(node_types.items()):
        print(f"  {ntype}: {count}")

    print(f"\nRelationship types:")
    rel_types = {}
    for u, v, data in G.edges(data=True):
        rel_type = data.get('relationship', 'unknown')
        rel_types[rel_type] = rel_types.get(rel_type, 0) + 1
    for rtype, count in sorted(rel_types.items()):
        print(f"  {rtype}: {count}")

    # Export graph
    print("\n" + "=" * 70)
    print("Exporting Knowledge Graph")
    print("=" * 70)

    # Export nodes
    nodes_data = []
    for node, data in G.nodes(data=True):
        node_dict = {'node_id': node, **data}
        nodes_data.append(node_dict)

    nodes_df = pd.DataFrame(nodes_data)
    nodes_file = output_dir / 'knowledge_graph_nodes.csv'
    nodes_df.to_csv(nodes_file, index=False)
    print(f"  ✓ Saved: {nodes_file} ({len(nodes_df)} nodes)")

    # Export edges
    edges_data = []
    for u, v, data in G.edges(data=True):
        edge_dict = {'source': u, 'target': v, **data}
        edges_data.append(edge_dict)

    edges_df = pd.DataFrame(edges_data)
    edges_file = output_dir / 'knowledge_graph_edges.csv'
    edges_df.to_csv(edges_file, index=False)
    print(f"  ✓ Saved: {edges_file} ({len(edges_df)} edges)")

    # Export detailed tag information with hierarchy
    print("\nCreating detailed tag hierarchy...")
    tag_hierarchy = {}

    for tag_id, tag in tag_registry.tags.items():
        # Find what influences and is influenced by this tag
        influences = [v for u, v in G.edges(tag_id) if G.edges[u, v].get('relationship') == 'influences']
        influenced_by = [u for u, v in G.edges() if v == tag_id and G.edges[u, v].get('relationship') == 'influences']

        # Find problems affecting this tag
        affected_by_problems = [u for u, v in G.edges() if v == tag_id and G.nodes[u].get('type') == 'problem']

        tag_hierarchy[tag_id] = {
            'name': tag.name,
            'description': tag.description,
            'unit': tag.unit,
            'equipment': tag.equipment,
            'hierarchy': ['Plant', 'Unit_100', 'Line_A', tag.equipment, tag_id],
            'min_val': tag.min_val,
            'max_val': tag.max_val,
            'normal_range': list(tag.normal_range),
            'type': tag.type,
            'influences': influences,
            'influenced_by': influenced_by,
            'affected_by_problems': affected_by_problems,
            'normal_behavior': {
                'Charging': f'Should increase during charging if level or flow tag' if 'L' in tag_id or 'F' in tag_id else 'Monitoring',
                'Reaction': f'Should be controlled around setpoint' if 'T001' in tag_id or 'P001' in tag_id else 'Operating',
                'Cooling': f'Should decrease' if 'T' in tag_id else 'Operating',
            }
        }

    hierarchy_file = output_dir / 'tag_hierarchy.json'
    with open(hierarchy_file, 'w') as f:
        json.dump(tag_hierarchy, f, indent=2)
    print(f"  ✓ Saved: {hierarchy_file}")

    # Export GraphML for visualization tools (Gephi, Cytoscape, etc.)
    graphml_file = output_dir / 'knowledge_graph.graphml'
    nx.write_graphml(G, graphml_file)
    print(f"  ✓ Saved: {graphml_file}")

    # Create example queries/insights
    print("\n" + "=" * 70)
    print("Example Knowledge Graph Queries")
    print("=" * 70)

    # Most influential tags (out-degree)
    out_degrees = dict(G.out_degree())
    top_influencers = sorted(out_degrees.items(), key=lambda x: x[1], reverse=True)[:10]
    print("\nMost influential tags (affect many others):")
    for tag, degree in top_influencers:
        if G.nodes[tag].get('type') == 'tag':
            print(f"  {tag}: influences {degree} other tags")

    # Most affected tags (in-degree)
    in_degrees = dict(G.in_degree())
    top_affected = sorted(in_degrees.items(), key=lambda x: x[1], reverse=True)[:10]
    print("\nMost affected tags (influenced by many factors):")
    for tag, degree in top_affected:
        if G.nodes[tag].get('type') == 'tag':
            print(f"  {tag}: influenced by {degree} factors")

    # Tags affected by most problems
    tags_by_problems = {}
    for problem_id in [n for n in G.nodes() if G.nodes[n].get('type') == 'problem']:
        for target in G.neighbors(problem_id):
            if G.nodes[target].get('type') == 'tag':
                tags_by_problems[target] = tags_by_problems.get(target, 0) + 1

    print("\nTags most commonly affected by problems:")
    for tag, count in sorted(tags_by_problems.items(), key=lambda x: x[1], reverse=True)[:10]:
        print(f"  {tag}: affected by {count} different problem types")

    print("\n" + "=" * 70)
    print("✓ Knowledge graph generation complete!")
    print("=" * 70)

    return G


if __name__ == "__main__":
    config_dir = Path(__file__).parent / 'config'
    output_dir = Path(__file__).parent / 'output'

    G = create_knowledge_graph(config_dir, output_dir)
