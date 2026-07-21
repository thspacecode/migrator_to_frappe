from hamilton.driver import Driver


def print_mermaid(dr: Driver) -> None:
	"""Write the public Hamilton DAG as Mermaid without requiring Graphviz."""
	nodes = sorted(
		(node for node in dr.graph.get_nodes() if not (node.user_defined and node.name.startswith("_"))),
		key=lambda node: node.name,
	)
	node_ids = {node.name: f"n{index}" for index, node in enumerate(nodes)}
	lines = ["flowchart TB"]

	for node in nodes:
		label = node.name.replace('"', "&quot;")
		suffix = " (input)" if node.user_defined else ""
		lines.append(f'    {node_ids[node.name]}["{label}{suffix}"]')

	for node in nodes:
		for dependency in node.dependencies:
			if dependency.name in node_ids:
				lines.append(f"    {node_ids[dependency.name]} --> {node_ids[node.name]}")

	print("\n".join(lines) + "\n")
