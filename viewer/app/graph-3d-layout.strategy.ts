import { Graph3dLayoutMode } from './graph-3d-layout-mode';
import { RenderGraph } from './render-graph.models';

export interface Graph3dLayoutStrategy {
  readonly mode: Graph3dLayoutMode;
  project(graph: RenderGraph): RenderGraph;
}
