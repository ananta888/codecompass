import { Output,EventEmitter,ElementRef, effect, Component, Input, OnChanges, OnInit, SimpleChanges, inject, signal, computed, ChangeDetectionStrategy } from '@angular/core';



import { GenericGraphModel, GraphNode } from './graph.model';
import { GraphLayoutMode } from './graph-layout-mode';
import { Graph3dLayoutMode } from './graph-3d-layout-mode';
import { GraphStateService } from './graph-state.service';
import { GraphAdapterService } from './graph-adapter.service';
import { GraphToolbarComponent } from './graph-toolbar.component';
import { GraphDetailPanelComponent } from './graph-detail-panel.component';


import { SimpleGraphViewComponent } from './simple-graph-view.component';
import { Graph2dViewComponent } from './graph-2d-view.component';
import { Graph3dViewComponent } from './graph-3d-view.component';
import { GraphVisualProfileFacade } from './graph-visual-profile.facade';
import { GraphVisualProjectionService } from './graph-visual-projection.service';
import { GraphColorService } from './graph-color.service';
import { GraphDomainLegendComponent } from './graph-domain-legend.component';
import { GraphEdgeLegendComponent } from './graph-edge-legend.component';
import { GraphVisualSettingsComponent } from './graph-visual-settings.component';
import { GraphViewportStatusComponent } from './graph-viewport-status.component';
import { GraphViewportSummaryService } from './graph-viewport-summary.service';
import {
  presentDomainLegend,
  presentEdgeWidthLegend,
  presentNodeSizeLegend,
  presentRelationLegend,
} from './graph-legend.presentation';

@Component({
  standalone: true,
  selector: 'app-graph-viewer',
  changeDetection: ChangeDetectionStrategy.OnPush,
  providers: [GraphStateService, GraphVisualProfileFacade],
  imports: [
    GraphToolbarComponent,
    GraphDetailPanelComponent,


    SimpleGraphViewComponent,
    Graph2dViewComponent,
    Graph3dViewComponent,
    GraphDomainLegendComponent,
    GraphEdgeLegendComponent,
    GraphVisualSettingsComponent,
    GraphViewportStatusComponent,
],
  template: `
    <div class="gv-shell" data-testid="codecompass-graph-viewer">
      <details class="toolbox"><summary>Ansicht · Layout · Filter &nbsp; / &nbsp; {{ state.viewMode().toUpperCase() }} · {{state.filteredNodes().length}} Knoten · {{state.filteredEdges().length}} Kanten</summary><app-graph-toolbar
        [activeMode]="state.viewMode()"
        [layoutMode]="layoutMode"
        [graph3dLayoutMode]="graph3dLayoutMode"
        [filter]="state.filter()"
        [nodeKinds]="state.nodeKindInventory()"
        [edgeTypes]="state.edgeTypeInventory()"
        [domainOptions]="domainFilterOptions()"
        [relationOptions]="relationFilterOptions()"
        [neighborhoodDepth]="state.focusHopDepth()"
        [neighborhoodAnchorLabel]="state.focusNodeLabel()"
        [visibleNodeCount]="state.filteredNodes().length"
        [visibleEdgeCount]="state.filteredEdges().length"
        [webglAvailable]="true"
        (viewModeChange)="setViewMode($event)"
        (layoutModeChange)="layoutMode = $event"
        (graph3dLayoutModeChange)="graph3dLayoutMode = $event"
        (filterChange)="state.updateFilter($event)"
        (filterReset)="state.resetFilter()"
        (neighborhoodDepthChange)="state.setNeighborhoodDepth($event)"
      />

      <app-graph-viewport-status [summary]="viewportSummary()" /></details>

      <div class="gv-visual-controls" aria-label="Graphvisualisierung">
        @if (profiles.activeProfile().legend.showDomains) {
          <app-graph-domain-legend
            [open]="domainLegendOpen()"
            [entries]="domainLegend()"
            [nodeSizeLegend]="nodeSizeLegend()"
            [showNodeSize]="state.viewMode() !== 'simple'"
            (openChange)="openDomainLegend($event)"
            (domainVisibilityChange)="state.setDomainVisible($event.id, $event.visible)"
            (domainHovered)="state.hoveredDomainId.set($event)"
            (clearHighlight)="state.clearHover()"
          />
        }
        @if (profiles.activeProfile().legend.showRelations) {
          <app-graph-edge-legend
            [open]="edgeLegendOpen()"
            [entries]="edgeLegend()"
            [widthLegend]="edgeWidthLegend()"
            [showEdgeWidth]="state.viewMode() !== 'simple'"
            (openChange)="openEdgeLegend($event)"
            (relationVisibilityChange)="state.setEdgeTypeVisible($event.id, $event.visible)"
            (relationHovered)="state.hoveredRawEdgeType.set($event)"
            (clearHighlight)="state.clearHover()"
          />
        }
        @if(state.viewMode()==='3d'){
          <label style="cursor:pointer;font-size:13px"><input type="checkbox" [checked]="heat" (change)="heat=!heat"> Vernetzung</label>
          @if(heat){<span style="font-size:12px">0 <span style="display:inline-block;width:90px;height:10px;border-radius:4px;background:linear-gradient(90deg,#845ec2,#f65c78,#ffac44,#ffe58a)"></span> {{maxDegree()}} Kanten</span>}
        }
        <app-graph-visual-settings
          [open]="settingsOpen()"
          [metricCapabilities]="metricCapabilities()"
          [domainOptions]="domainColorOptions()"
          (openChange)="openSettings($event)"
        />
      </div>

      <div class="gv-body">
        <div class="gv-renderer">
          <ng-content select=".projection"/>
          @switch (state.viewMode()) {
            @case ('simple') {
              <app-simple-graph-view
                [graph]="state.filteredGraph()"
                [visualProjection]="visualProjection()"
                [highlightedNodeIds]="highlightedNodeIds()"
                [highlightedEdgeIds]="highlightedEdgeIds()"
                [selectedNode]="state.selectedNode()"
                [selectedEdge]="state.selectedEdge()"
                (nodeSelected)="onNodeSelectedSimple($event)"
                (edgeSelected)="state.selectEdge($event)"
              />
            }
            @case ('2d') {
              <app-graph-2d-view
                [graph]="state.graph()"
                [visualProjection]="visualProjection()"
                [visibleNodeIds]="visibleNodeIds()"
                [visibleEdgeIds]="visibleEdgeIds()"
                [highlightedNodeIds]="highlightedNodeIds()"
                [highlightedEdgeIds]="highlightedEdgeIds()"
                [layoutMode]="layoutMode"
                [selectedNode]="state.selectedNode()"
                [selectedEdge]="state.selectedEdge()"
                (nodeSelected)="state.selectNode($event);picked.emit($event.id)"
                (edgeSelected)="state.selectEdge($event)"
              />
            }
            @case ('3d') {
              <app-graph-3d-view [software]="!webglAvailable" [heat]="heat" [maxDegree]="maxDegree()"
                [graph]="state.filteredGraph()"
                [layoutMode]="graph3dLayoutMode"
                [interactionContextKey]="graphInteractionContextKey"
                [visualProjection]="visualProjection()"
                [visibleNodeIds]="visibleNodeIds()"
                [visibleEdgeIds]="visibleEdgeIds()"
                [highlightedNodeIds]="highlightedNodeIds()"
                [highlightedEdgeIds]="highlightedEdgeIds()"
                [selectedNode]="state.selectedNode()"
                [selectedEdge]="state.selectedEdge()"
                (nodeSelected)="state.selectNode($event);picked.emit($event.id)"
                (edgeSelected)="state.selectEdge($event)"
              />
            }
          }
        </div>

        <div class="gv-detail" [class.open]="state.selectedNode() || state.selectedEdge() || chatOpen">
          <ng-content/>
          @if (state.selectedNode() || state.selectedEdge()) {
            <details [open]="!!state.selectedEdge()"><summary>Quellen, Metadaten & Fokus</summary>
            <app-graph-detail-panel
              [selectedNode]="state.selectedNode()"
              [selectedEdge]="state.selectedEdge()"
              [focusActive]="!!state.focusNodeId()"
              [focusHopDepth]="state.focusHopDepth()"
              (closed)="state.clearSelection()"
              (focusRequested)="state.setFocus(state.selectedNode()!.id, $event)"
              (focusCleared)="state.setFocus(null, 0)"


            />
            </details>
          }
        </div>
      </div>

    </div>
  `,
  styles: [`
    :host { display: flex; flex-direction: column; flex: 1; min-height: 0; }
    .gv-shell { display: flex; flex-direction: column; flex: 1; min-height: 0; border: 1px solid var(--border); border-radius: var(--radius-control); overflow-x: hidden; overflow-y: auto; }
    .toolbox{background:#f1f5f9}.toolbox summary{padding:9px 14px;cursor:pointer;color:#274460;font-weight:600}
    .gv-visual-controls { flex-wrap:wrap;display: flex; justify-content: flex-end; align-items: center; gap: .35rem; padding: .25rem .55rem; background: var(--surface-soft); border-bottom: 1px solid var(--border); flex-shrink: 0; }
    .gv-body { position:relative; display: flex; flex: 1 0 18rem; min-height: 18rem; overflow: hidden; }
    .gv-renderer { display: flex; flex-direction: column; flex: 1; min-height: 0; overflow: hidden; }
    .gv-detail { width: 320px; border-left: 1px solid var(--border); overflow-y: auto; background: var(--surface-soft); flex-shrink: 0; }

    .gv-detail:not(.open){display:none}
    .gv-detail{width:clamp(340px,31vw,460px);background:white;overscroll-behavior:contain}
    .gv-detail summary{padding:14px;cursor:pointer;font-weight:600;background:#eff5fa}
    @media(max-width:850px){
      .gv-detail{position:absolute;inset:auto 5px 5px;max-height:56%;width:auto;z-index:5;border:1px solid #cadae3;border-radius:20px;box-shadow:0 6px 26px #0e253844}
      .gv-body:has(.gv-detail.open){min-height:clamp(510px,78dvh,800px)}
      .gv-body:has(.gv-detail.open)>:first-child{height:45%;min-height:0}
    }
  `],
})
export class GraphViewerComponent implements OnChanges, OnInit {
  @Input() rawGraphData: unknown = null;


  readonly state = inject(GraphStateService);
  readonly profiles = inject(GraphVisualProfileFacade);
  private readonly adapter = inject(GraphAdapterService);

  private readonly projection = inject(GraphVisualProjectionService);
  private readonly colors = inject(GraphColorService);
  private readonly viewportSummaries = inject(GraphViewportSummaryService);



  readonly domainLegendOpen = signal(false);
  readonly edgeLegendOpen = signal(false);
  readonly settingsOpen = signal(false);

  readonly metricCapabilities = computed(() => this.state.graph()?.metadata.metricCapabilities ?? []);
  readonly baseVisualProjection = computed(() => {
    const graph = this.state.graph();
    return graph ? this.projection.project(graph, this.profiles.activeProfile()) : null;
  });
  readonly visibleNodeIds = computed<ReadonlySet<string>>(() =>
    new Set(this.state.filteredNodes().map(node => node.id)),
  );
  readonly visibleEdgeIds = computed<ReadonlySet<string>>(() =>
    new Set(this.state.filteredEdges().map(edge => edge.id)),
  );
  readonly visualProjection = computed(() => {
    const graph = this.state.graph();
    const base = this.baseVisualProjection();
    if (!graph || !base) return null;
    return this.projection.withVisibility(
      base,
      graph,
      this.visibleNodeIds(),
      this.visibleEdgeIds(),
    );
  });
  readonly domainLegend = computed(() => presentDomainLegend(
    this.visualProjection()?.domainLegend ?? [],
    this.state.filter().domains,
  ));
  readonly edgeLegend = computed(() => presentRelationLegend(
    this.visualProjection()?.relationLegend ?? [],
    this.state.filter().edgeTypes,
  ));
  readonly nodeSizeLegend = computed(() => presentNodeSizeLegend(
    this.profiles.activeProfile(),
    this.metricCapabilities(),
    Object.values(this.baseVisualProjection()?.nodeStyles ?? {}).map(style => style.baseSize),
  ));
  readonly edgeWidthLegend = computed(() => presentEdgeWidthLegend(
    this.profiles.activeProfile(),
    this.metricCapabilities(),
    this.representativeEdgeBreakdown(),
    Object.values(this.baseVisualProjection()?.edgeStyles ?? {}).map(style => style.baseThickness),
  ));
  readonly representativeEdgeBreakdown = computed(() => {
    const projection = this.baseVisualProjection();
    if (!projection) return [];
    const selectedId = this.state.selectedEdge()?.id;
    if (selectedId && projection.edgeStyles[selectedId]) return projection.edgeStyles[selectedId].breakdown;
    const styles = Object.values(projection.edgeStyles)
      .sort((left, right) => left.baseThickness - right.baseThickness || left.edgeId.localeCompare(right.edgeId));
    return styles[Math.floor(styles.length / 2)]?.breakdown ?? [];
  });
  readonly domainColorOptions = computed(() => this.domainLegend().map(entry => ({
    domainId: entry.domainId,
    label: entry.label,
    color: entry.color,
  })));
  readonly domainFilterOptions = computed(() => this.domainLegend().map(entry => ({
    domainId: entry.domainId,
    label: entry.label,
    nodeCount: entry.totalNodes,
    visibleNodeCount: entry.visibleNodes,
    color: entry.color,
  })));
  readonly relationFilterOptions = computed(() => this.edgeLegend().map(entry => ({
    relationType: entry.rawEdgeType,
    label: entry.label,
    edgeCount: entry.totalEdges,
    visibleEdgeCount: entry.visibleEdges,
    color: entry.color,
    semanticState: entry.semanticState,
  })));
  readonly viewportSummary = computed(() => {
    const graph = this.state.graph();
    if (!graph) return null;
    return this.viewportSummaries.project(
      graph,
      this.visibleNodeIds(),
      this.visibleEdgeIds(),
    );
  });
  readonly highlightedNodeIds = computed<ReadonlySet<string>>(() => {
    const domainId = this.state.hoveredDomainId();
    const graph = this.state.graph();
    if (!domainId || !graph) return new Set();
    return new Set(graph.nodes
      .filter(node => this.colors.resolveCanonicalDomain(node).canonicalId === domainId)
      .map(node => node.id));
  });
  readonly highlightedEdgeIds = computed<ReadonlySet<string>>(() => {
    const relation = this.state.hoveredRawEdgeType();
    const graph = this.state.graph();
    if (!relation || !graph) return new Set();
    return new Set(graph.edges
      .filter(edge => (edge.rawEdgeType ?? edge.edgeType) === relation)
      .map(edge => edge.id));
  });

  graph: GenericGraphModel | null = null;
  heat = false;
  readonly maxDegree = computed(()=>{
    const counts=new Map<string,number>();let max=0;
    for(const e of this.state.filteredEdges())for(const k of [e.source,e.target]){
      const v=(counts.get(k)??0)+(e.multiplicity??1);counts.set(k,v);max=Math.max(max,v)
    }
    return max;
  });
  private host=inject(ElementRef<HTMLElement>);
  private resetScroll=effect(()=>{
    this.state.selectedNode();
    this.state.selectedEdge();
    const panel=this.host.nativeElement.querySelector('.gv-detail');
    if(panel)panel.scrollTop=0;
  });
  @Output() picked=new EventEmitter<string>();
  @Input() chatOpen=false;
  webglAvailable = true;
  layoutMode: GraphLayoutMode = 'tier';
  graph3dLayoutMode: Graph3dLayoutMode = 'radial';
  graphInteractionContextKey = '';

  ngOnInit(): void {
    try {
      const c = document.createElement('canvas');
      this.webglAvailable = !!(c.getContext('webgl2'));
    } catch {
      this.webglAvailable = false;
    }

  }

  setViewMode(mode: import('./graph-view-mode').GraphViewMode): void {

    this.state.setViewMode(mode);
  }

  ngOnChanges(changes: SimpleChanges): void {
    if (!changes['rawGraphData']) return;
    if (this.rawGraphData) {
      const graph = this.adapter.fromDomainArtifact(this.rawGraphData);
      const logicalContext = this.graphContext(graph);
      const sameLogicalGraph = Boolean(
        this.hasStableWindowIdentity(graph)
        && logicalContext === this.graphInteractionContextKey,
      );
      this.graph = graph;
      if (sameLogicalGraph) {
        this.state.updateGraphWindow(graph);
      } else {
        this.state.setGraph(graph);
        this.profiles.load(logicalContext);
      }
      this.graphInteractionContextKey = logicalContext;
    } else {
      this.graph = null;
      this.graphInteractionContextKey = '';
      this.state.setGraph({ nodes: [], edges: [], metadata: { sourceRef: '', sourceKind: '', nodeCount: 0, edgeCount: 0 }, warnings: [] });
    }
  }

  private graphContext(graph: GenericGraphModel): string {
    const metadata = graph.metadata;
    const contentRevision = this.contextText(metadata['content_graph_revision']);
    const evidenceRevision = this.contextText(metadata['evidence_graph_revision'])
      || this.contextText(metadata['parent_graph_revision'])
      || this.contextText(metadata.graphRevision)
      || 'legacy';
    const domainScope = this.contextText(metadata['domain_scope']) || 'all';
    const subdomains = metadata['include_subdomains'] === false ? 'direct' : 'descendants';
    const view = this.contextText(metadata['view']) || 'graph';
    return JSON.stringify([
      graph.metadata.sourceKind,
      graph.metadata.sourceRef,
      contentRevision,
      evidenceRevision,
      domainScope,
      subdomains,
      view,
    ]);
  }

  private contextText(value: unknown): string {
    return typeof value === 'string' ? value.trim() : '';
  }

  private hasStableWindowIdentity(graph: GenericGraphModel): boolean {
    return Boolean(
      graph.metadata.sourceKind
      && graph.metadata.sourceRef
      && (
        this.contextText(graph.metadata['content_graph_revision'])
        || this.contextText(graph.metadata['evidence_graph_revision'])
        || this.contextText(graph.metadata['parent_graph_revision'])
      ),
    );
  }

  onNodeSelectedSimple(node: GraphNode): void {
    this.state.selectNode(node);
  }

  openDomainLegend(open: boolean): void {
    this.domainLegendOpen.set(open);
    if (open) {
      this.edgeLegendOpen.set(false);
      this.settingsOpen.set(false);
    }
  }

  openEdgeLegend(open: boolean): void {
    this.edgeLegendOpen.set(open);
    if (open) {
      this.domainLegendOpen.set(false);
      this.settingsOpen.set(false);
    }
  }

  openSettings(open: boolean): void {
    this.settingsOpen.set(open);
    if (open) {
      this.domainLegendOpen.set(false);
      this.edgeLegendOpen.set(false);
    }
  }
}
