import { Node, Edge } from "reactflow";
import dagre from "dagre";

const dagreGraph = new dagre.graphlib.Graph();
dagreGraph.setDefaultEdgeLabel(() => ({}));

// Define node and edge dimensions for layout calculation
const NODE_WIDTH = 200; // Adjust based on your node component's average width
const NODE_HEIGHT = 100; // Adjust based on your node component's average height

export function layoutWorkflow(nodes: Node[], edges: Edge[]): Node[] {
  dagreGraph.setGraph({ rankdir: "LR" }); // Left-to-right layout

  nodes.forEach((node) => {
    dagreGraph.setNode(node.id, { width: NODE_WIDTH, height: NODE_HEIGHT });
  });

  edges.forEach((edge) => {
    dagreGraph.setEdge(edge.source, edge.target);
  });

  dagre.layout(dagreGraph);

  return nodes.map((node) => {
    const nodeWithPosition = dagreGraph.node(node.id);
    return {
      ...node,
      // Position the node top-left based on dagre's center calculation
      position: {
        x: nodeWithPosition.x - NODE_WIDTH / 2,
        y: nodeWithPosition.y - NODE_HEIGHT / 2,
      },
    };
  });
}
