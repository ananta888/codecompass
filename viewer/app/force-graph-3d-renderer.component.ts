import {
  AfterViewInit,
  ChangeDetectionStrategy,
  ChangeDetectorRef,
  Component,
  ElementRef,
  EventEmitter,
  inject,
  Input,
  OnChanges,
  OnDestroy,
  Output,
  SimpleChanges,
  ViewChild,
} from '@angular/core';

import {Line, LineDashedMaterial, BufferGeometry, Vector3} from 'three';
import type { ForceGraph3DInstance } from '3d-force-graph';

import {
  DEFAULT_RENDER_HIGHLIGHT_FACTORS,
  RenderEdgeStyle,
  RenderGraph,
  RenderGraphEdge,
  RenderGraphNode,
  RenderLimitExceeded,
  RenderLimitStrategy,
  RenderNodeStyle,
} from './render-graph.models';
import { FORCE_GRAPH_3D_FACTORY } from './force-graph-3d-factory.port';

interface ForceGraphNodeData {
  readonly id: string;
  readonly label: string;
  readonly kind: string;
  readonly x?: number;
  readonly y?: number;
  readonly z?: number;
  readonly fx?: number;
  readonly fy?: number;
  readonly fz?: number;
}

interface ForceGraphLinkData {
  readonly id: string;
  readonly source: string;
  readonly target: string;
  readonly label: string;
}

const FORCE_WARMUP_TICKS = 60;
const FORCE_COOLDOWN_TICKS = Number.POSITIVE_INFINITY;
const FORCE_COOLDOWN_TIME_MS = 6_000;

export function renderGraphTooltipElement(text: string): HTMLElement {
  const element = document.createElement('div');
  element.textContent = text;
  return element;
}

@Component({
  selector: 'app-force-graph-3d-renderer',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (limitExceeded; as exceeded) {
      <section class="fallback-msg limit-msg" role="status">
        <strong>3D render limit exceeded.</strong>
        <span>
          {{ exceeded.nodeCount }} nodes / {{ exceeded.edgeCount }} edges;
          allowed {{ exceeded.nodeLimit ?? 'unlimited' }} / {{ exceeded.edgeLimit ?? 'unlimited' }}.
          Filter or focus a subgraph to continue.
        </span>
      </section>
    } @else if (webglUnavailable) {
      <section class="fallback-msg" role="status">
        <strong>WebGL is not available.</strong>
        <span>Use another available graph view instead.</span>
      </section>
    } @else if (reducedMotionBlocksGraph) {
      <section class="fallback-msg" role="status">
        <strong>Reduced motion is enabled.</strong>
        <span>The moving 3D simulation is disabled; use another available graph view instead.</span>
      </section>
    } @else if (error) {
      <p class="error-msg" role="alert">{{ error }}</p>
    } @else if (!graph || graph.nodes.length === 0) {
      <p class="status-msg">No nodes to display.</p>
    }
    @if (loading && graph && graph.nodes.length > 0) {
      <p class="status-msg overlay-msg" role="status">Loading 3D renderer…</p>
    }
    <div
      #container
      class="fg3d-container"
      aria-hidden="true"
      [style.visibility]="showCanvas ? 'visible' : 'hidden'"
    ></div>
  `,
  styles: [`
    :host { display: flex; flex: 1; width: 100%; height: 100%; min-height: 0; position: relative; overflow: hidden; }
    .fg3d-container { position: absolute; inset: 0; width: 100%; height: 100%; min-height: 0; overflow: hidden; background: #0f172a; }
    .fallback-msg { display: grid; gap: .35rem; padding: 1.5rem; color: #cbd5e1; line-height: 1.5; position: relative; z-index: 2; }
    .limit-msg { color: #fde68a; }
    .error-msg { color: #fecaca; padding: .75rem; position: relative; z-index: 2; }
    .status-msg { color: #94a3b8; padding: .75rem; font-style: italic; position: relative; z-index: 2; }
    .overlay-msg { position: absolute; top: .5rem; left: .5rem; z-index: 3; margin: 0; background: rgba(15, 23, 42, .78); color: #e2e8f0; border-radius: 4px; padding: .35rem .5rem; font-size: .8rem; }
  `],
})
export class ForceGraph3dRendererComponent implements OnChanges, AfterViewInit, OnDestroy {
  @ViewChild('container', { static: true }) containerRef!: ElementRef<HTMLElement>;

  @Input() graph: RenderGraph | null = null;
  @Input() nodeStyles: Readonly<Record<string, Readonly<RenderNodeStyle>>> = {};
  @Input() edgeStyles: Readonly<Record<string, Readonly<RenderEdgeStyle>>> = {};
  @Input() selectedNodeId: string | null = null;
  /**
   * Optional visual focus, kept separate from the domain selection. Consumers
   * that omit this input retain the legacy selection-as-focus behaviour.
   */
  @Input() focusedNodeId: string | null | undefined = undefined;
  @Input() selectedEdgeId: string | null = null;
  @Input() visibleNodeIds: ReadonlySet<string> | null = null;
  @Input() visibleEdgeIds: ReadonlySet<string> | null = null;
  @Input() highlightedNodeIds: ReadonlySet<string> = new Set();
  @Input() highlightedEdgeIds: ReadonlySet<string> = new Set();
  @Input() nodeRenderLimit: number | null = null;
  @Input() edgeRenderLimit: number | null = null;
  @Input() limitStrategy: RenderLimitStrategy = 'none';

  @Output() nodeSelected = new EventEmitter<string>();
  @Output() edgeSelected = new EventEmitter<string>();
  @Output() selectionCleared = new EventEmitter<void>();
  @Output() availabilityChange = new EventEmitter<boolean>();

  loading = false;
  error = '';
  webglUnavailable = false;
  reducedMotion = false;
  limitExceeded: RenderLimitExceeded | null = null;

  get showCanvas(): boolean {
    return !this.webglUnavailable
      && !this.reducedMotionBlocksGraph
      && !this.error
      && !this.limitExceeded
      && Boolean(this.graph?.nodes.length);
  }

  get reducedMotionBlocksGraph(): boolean {
    return this.reducedMotion
      && Boolean(this.graph?.nodes.length)
      && !this.isCompletelyFixed(this.graph);
  }

  private readonly factory = inject(FORCE_GRAPH_3D_FACTORY);
  private readonly cdr = inject(ChangeDetectorRef);
  private renderer: ForceGraph3DInstance | null = null;
  private labelFrame = 0;
  private labels = new Map<string,HTMLElement>();
  private positionLabels = () => {
    this.labelFrame=requestAnimationFrame(this.positionLabels);
    const r=this.renderer,host=this.containerRef.nativeElement;
    if(!r)return;
    const points=r.graphData().nodes;
    const compact=host.clientWidth<500;
    if(points.length>16&&!this.selectedNodeId&&!this.labels.size)return;
    const boxes:number[][]=[];
    const active=new Set<string>();
    for(const n of points){
      const id=String(n.id),model=this.nodeMap.get(id);
      if(!model || n.x==null || n.y==null || n.z==null) continue;
      const selected=id===this.selectedNodeId;
      if(!selected && (points.length>16 || (this.selectedNodeId && compact))) continue;
      const p=r.graph2ScreenCoords(n.x,n.y,n.z);
      if(!Number.isFinite(p.x+p.y))continue;
      active.add(id);
      let label=this.labels.get(id);
      if(!label || !label.isConnected){
        label=document.createElement('span');
        label.className='cc-label';
        label.style.cssText='position:absolute;pointer-events:auto;cursor:pointer;left:0;top:0;z-index:2;background:#091628df;border-radius:6px;color:#dcfafa;padding:4px 8px;font:600 12px/1.35 system-ui;max-width:min(270px,75%);overflow-wrap:anywhere;white-space:pre-line';
        label.onclick=e=>{e.stopPropagation();this.nodeSelected.emit(id)};host.append(label);this.labels.set(id,label);
      }
      const text=(model.label.length>30&&!selected?model.label.slice(0,27)+'…':model.label)+(selected && !compact && model.description?'\n'+model.description.slice(0,compact?72:155)+(model.description.length>(compact?72:155)?'…':''):'');
      if(label.textContent!==text)label.textContent=text;
      const half=Math.min(135,host.clientWidth*.37);
      if(selected)p.x=Math.max(half,Math.min(p.x,host.clientWidth-half));
      let x=p.x,y=p.y+(model.kind==='domain'?24:16);
      if(compact){
        const w=label.offsetWidth/2,h=label.offsetHeight;
        x=Math.max(w+4,Math.min(x,host.clientWidth-w-4));
        const clamp=(v:number)=>Math.max(4,Math.min(v,host.clientHeight-h-4));
        y=clamp(y);
        for(let i=0;i<16;i++){
          const v=clamp(y+(i%2?-1:1)*Math.ceil(i/2)*(h+5));
          if((Math.abs(x-p.x)>w+10||v>p.y+10||v+h<p.y-10)&& !boxes.some(([a,b,c,d])=>x+w+4>a && x-w-4<c && v+h+4>b && v-4<d)){y=v;break}
        }
        boxes.push([x-w,y,x+w,y+h]);
        const dx=p.x-x,dy=p.y-y-h/2;
        label.style.setProperty('--leader',Math.max(0,Math.hypot(dx,dy)-10)+'px');
        label.style.setProperty('--angle',Math.atan2(dy,dx)+'rad');
      }
      const transform='translate('+Math.round(x)+'px,'+Math.round(y)+'px) translateX(-50%)';
      if(label.style.transform!==transform)label.style.transform=transform;
    }
    for(const [id,el] of this.labels)if(!active.has(id)){el.remove();this.labels.delete(id)}
  };
  private readonly nodeMap = new Map<string, RenderGraphNode>();
  private readonly edgeMap = new Map<string, RenderGraphEdge>();
  private focalNodeId: string | null = null;
  private readonly neighbourIds = new Set<string>();
  private resizeObserver: ResizeObserver | null = null;
  private renderSequence = 0;
  private topologyIdentity = '';
  private layoutFitSequence = 0;
  private cancelLayoutFitFrame: (() => void) | null = null;
  private destroyed = false;

  ngOnChanges(changes: SimpleChanges): void {
    const graphChanged = Boolean(changes['graph']);
    let topologyChanged = false;
    if (graphChanged) {
      this.rebuildLookups();
      const nextIdentity = this.graphTopologyIdentity();
      topologyChanged = nextIdentity !== this.topologyIdentity;
      this.topologyIdentity = nextIdentity;
    }
    const limitsChanged = Boolean(
      changes['nodeRenderLimit'] || changes['edgeRenderLimit'] || changes['limitStrategy'],
    );
    const selectedNodeChanged = Boolean(changes['selectedNodeId']);
    const focusedNodeChanged = Boolean(changes['focusedNodeId'])
      || (this.focusedNodeId === undefined && selectedNodeChanged);
    const focusLimitNeedsRebuild = focusedNodeChanged
      && this.limitStrategy === 'focus'
      && this.exceedsConfiguredLimit();
    const nextReducedMotion = topologyChanged ? this.prefersReducedMotion() : this.reducedMotion;
    const reducedMotionRequiresFallback = topologyChanged
      && nextReducedMotion
      && !this.isCompletelyFixed(this.graph);

    if (
      topologyChanged
      && !limitsChanged
      && !focusLimitNeedsRebuild
      && !reducedMotionRequiresFallback
      && this.renderer
      && !this.exceedsConfiguredLimit()
    ) {
      this.reducedMotion = nextReducedMotion;
      this.updateRendererGraphData();
      this.setHighlightState(this.effectiveFocusedNodeId());
      this.applyVisualProjection();
      return;
    }

    if (topologyChanged || limitsChanged || focusLimitNeedsRebuild) {
      void this.render();
      return;
    }

    if (
      graphChanged
      || changes['nodeStyles']
      || changes['edgeStyles']
      || changes['visibleNodeIds']
      || changes['visibleEdgeIds']
      || changes['highlightedNodeIds']
      || changes['highlightedEdgeIds']
      || selectedNodeChanged
      || focusedNodeChanged
      || changes['selectedEdgeId']
    ) {
      this.setHighlightState(this.effectiveFocusedNodeId());
      this.applyVisualProjection();
    }
  }

  ngAfterViewInit(): void {
    this.positionLabels();
    if (typeof ResizeObserver === 'undefined') return;
    this.resizeObserver = new ResizeObserver(() => this.resizeToContainer());
    this.resizeObserver.observe(this.containerRef.nativeElement);
  }

  ngOnDestroy(): void {
    cancelAnimationFrame(this.labelFrame);
    this.destroyed = true;
    this.renderSequence += 1;
    this.resizeObserver?.disconnect();
    this.resizeObserver = null;
    this.destroyRenderer();
  }

  private rebuildLookups(): void {
    this.nodeMap.clear();
    this.edgeMap.clear();
    this.graph?.nodes.forEach(node => this.nodeMap.set(node.id, node));
    this.graph?.edges.forEach(edge => this.edgeMap.set(edge.id, edge));
    this.setHighlightState(this.effectiveFocusedNodeId());
  }

  private effectiveFocusedNodeId(): string | null {
    return this.focusedNodeId === undefined ? this.selectedNodeId : this.focusedNodeId;
  }

  private graphTopologyIdentity(): string {
    if (!this.graph) return '';
    const nodeIds = this.graph.nodes.map(node => {
      const position = node.position;
      return position
        ? `${node.id}\u0000${position.x}\u0000${position.y}\u0000${position.z}\u0000${position.fixed}`
        : node.id;
    }).sort();
    const edges = this.graph.edges
      .map(edge => `${edge.id}\u0000${edge.sourceId}\u0000${edge.targetId}`)
      .sort();
    return JSON.stringify([nodeIds, edges]);
  }

  private resizeToContainer(): void {
    if (!this.renderer) return;
    const element = this.containerRef.nativeElement;
    const width = Math.max(1, element.clientWidth || element.getBoundingClientRect().width || 800);
    const height = Math.max(1, element.clientHeight || element.getBoundingClientRect().height || 500);
    this.renderer.width(width).height(height);
    this.fitSmall(this.renderer);
  }

  private setHighlightState(nodeId: string | null): void {
    this.focalNodeId = nodeId && this.nodeMap.has(nodeId) ? nodeId : null;
    this.neighbourIds.clear();
    if (!this.focalNodeId || !this.graph) return;
    for (const edge of this.graph.edges) {
      if (edge.sourceId === this.focalNodeId) this.neighbourIds.add(edge.targetId);
      if (edge.targetId === this.focalNodeId) this.neighbourIds.add(edge.sourceId);
    }
  }

  private nodeStyle(id: string): Readonly<RenderNodeStyle> {
    return this.nodeStyles[id] ?? { color: '#64748b', size: 5 };
  }

  private edgeStyle(id: string): Readonly<RenderEdgeStyle> {
    return this.edgeStyles[id] ?? { color: '#94a3b8', width: 1 };
  }

  private nodeColor(id: string): string {
    const base = this.nodeStyle(id).color;
    if (this.highlightedNodeIds.size) {
      return this.highlightedNodeIds.has(id) ? base : 'rgba(100,116,139,0.2)';
    }
    if (!this.focalNodeId) return id === this.selectedNodeId ? '#f59e0b' : base;
    if (id === this.focalNodeId) return '#f59e0b';
    if (this.neighbourIds.has(id)) return '#38bdf8';
    return 'rgba(100,116,139,0.25)';
  }

  private nodeValue(id: string): number {
    const style = this.nodeStyle(id);
    const factors = style.highlightFactors ?? DEFAULT_RENDER_HIGHLIGHT_FACTORS;
    if (this.highlightedNodeIds.has(id)) return style.size * factors.hover;
    if (id === this.focalNodeId || id === this.selectedNodeId) return style.size * factors.selected;
    if (this.neighbourIds.has(id)) return style.size * factors.connected;
    return this.nodeMap.get(id)?.kind==="domain"?style.size*3:style.size;
  }

  private edgeWidth(link: Record<string, unknown>): number {
    const id = String(link['id'] ?? '');
    const style = this.edgeStyle(id);
    const factors = style.highlightFactors ?? DEFAULT_RENDER_HIGHLIGHT_FACTORS;
    if (this.highlightedEdgeIds.has(id)) return style.width * factors.hover;
    if (id === this.selectedEdgeId) return style.width * factors.selected;
    if (!this.focalNodeId) return style.width;
    const { source, target } = this.linkEndpoints(link);
    return source === this.focalNodeId || target === this.focalNodeId
      ? style.width * factors.selected
      : style.width;
  }

  private edgeColor(link: Record<string, unknown>): string {
    const id = String(link['id'] ?? '');
    const base = this.edgeStyle(id).color;
    if (id === this.selectedEdgeId) return '#f59e0b';
    if (this.highlightedEdgeIds.size) {
      return this.highlightedEdgeIds.has(id) ? base : 'rgba(148,163,184,0.12)';
    }
    if(this.edgeMap.get(id)?.kind==='Verbindungen')return 'rgba(126,182,214,0.28)';
    if(this.edgeMap.get(id)?.kind==='references')return this.edgeMap.size>2000?'#62afdc':'#ffc96c';
    if (!this.focalNodeId) return base;
    const { source, target } = this.linkEndpoints(link);
    return source === this.focalNodeId || target === this.focalNodeId
      ? base
      : 'rgba(148,163,184,0.12)';
  }

  private linkEndpoints(link: Record<string, unknown>): { source: unknown; target: unknown } {
    const endpoint = (value: unknown) => (
      typeof value === 'object' && value !== null
        ? (value as { id?: unknown }).id
        : value
    );
    return { source: endpoint(link['source']), target: endpoint(link['target']) };
  }

  private applyVisualProjection(): void {
    if (!this.renderer) return;
    this.renderer
      .nodeColor((node: any) => this.nodeColor(String(node['id'])))
      .nodeVal((node: any) => this.nodeValue(String(node['id'])))
      .nodeVisibility((node: any) => !this.visibleNodeIds || this.visibleNodeIds.has(String(node['id'])))
      .nodeOpacity(this.focalNodeId ? 0.9 : 0.78)
      .nodeLabel((node: any) => {
        const id = String(node['id']);
        return renderGraphTooltipElement(this.nodeMap.get(id)?.tooltip ?? id);
      })
      .linkColor((link: any) => this.edgeColor(link))
      .linkWidth((link: any) => this.edgeMap.size>2000 ? 0 : this.edgeWidth(link))
      .linkDirectionalArrowLength((link:any)=>this.edgeMap.size>2000 || link.label==='Verbindungen'?0:4)
      .linkDirectionalArrowRelPos(.7)
      .linkDirectionalArrowColor(()=> '#ffcf73')
      .linkCurvature((link:any)=>link.label==='Verbindungen' ? 0.09 : 0)
      .linkThreeObject((link:any)=>{
        if(link.label!=='references'||this.edgeMap.size>2000)return null as any;
        const geo=new BufferGeometry().setFromPoints([new Vector3(),new Vector3()]);
        const mat=new LineDashedMaterial({color:this.edgeColor(link),dashSize:4,gapSize:2,transparent:true,opacity:.9});
        return new Line(geo,mat);
      })
      .linkOpacity(this.edgeMap.size>2000 ? 0.018 : 0.85)
      .optimizeNodeRendering(this.nodeMap.size>1000)
      .optimizeLinkRendering(this.edgeMap.size>2000)
      .linkPositionUpdate(this.edgeMap.size>2000?null as any:(obj:any,coords:any)=>{
        if(!obj?.material?.isLineDashedMaterial)return false;
        obj.visible=true;
        const {start:a,end:b}=coords,p=obj.geometry.attributes.position;
        p.setXYZ(0,a.x,a.y,a.z);p.setXYZ(1,b.x,b.y,b.z);p.needsUpdate=true;
        obj.computeLineDistances();obj.geometry.computeBoundingSphere();return true;
      })
      .linkVisibility((link: any) => !this.visibleEdgeIds || this.visibleEdgeIds.has(String(link['id'])))
      .linkLabel((link: any) => {
        const id = String(link['id']);
        return renderGraphTooltipElement(this.edgeMap.get(id)?.tooltip ?? id);
      });
    this.renderer.refresh();
    // Refresh recreates meshes. A stopped force simulation would leave them invisible.
    const active=this.renderer;
    requestAnimationFrame(()=>requestAnimationFrame(()=>{
      if(!this.destroyed && active===this.renderer)active.d3ReheatSimulation();
    }));
  }

  private updateRendererGraphData(): void {
    if (!this.renderer) return;
    const graph = this.renderGraph();
    const { nodes, links } = this.rendererData(graph);
    this.applySimulationProfile(this.renderer, graph);
    this.renderer.graphData({ nodes, links });
    this.scheduleLayoutFit(this.renderer, graph);
  }

  private rendererData(graph: RenderGraph | null): {
    nodes: ForceGraphNodeData[];
    links: ForceGraphLinkData[];
  } {
    return {
      nodes: (graph?.nodes ?? []).map(node => {
        const position = node.position;
        return {
          id: node.id,
          label: node.label,
          kind: node.kind,
          ...(position ? {
            x: position.x,
            y: position.y,
            z: position.z,
            ...(position.fixed ? {
              fx: position.x,
              fy: position.y,
              fz: position.z,
            } : {}),
          } : {}),
        };
      }),
      links: (graph?.edges ?? []).map(edge => ({
        id: edge.id,
        source: edge.sourceId,
        target: edge.targetId,
        label: edge.label,
      })),
    };
  }

  private applySimulationProfile(
    renderer: ForceGraph3DInstance,
    graph: RenderGraph | null,
  ): void {
    const completelyFixed = this.isCompletelyFixed(graph);
    renderer
      .warmupTicks(completelyFixed ? 0 : FORCE_WARMUP_TICKS)
      .cooldownTicks(completelyFixed ? 0 : FORCE_COOLDOWN_TICKS)
      .cooldownTime(completelyFixed ? 0 : FORCE_COOLDOWN_TIME_MS);
  }

  private isCompletelyFixed(graph: RenderGraph | null): boolean {
    return Boolean(graph?.nodes.length && graph.nodes.every(node => node.position?.fixed));
  }

  private scheduleLayoutFit(
    renderer: ForceGraph3DInstance,
    graph: RenderGraph | null,
  ): void {
    const sequence = this.cancelPendingLayoutFit();
    renderer.onEngineStop(() => undefined);
    if (!graph?.nodes.length) return;

    if (this.isCompletelyFixed(graph)) {
      this.fitAfterSceneCommit(renderer, sequence, this.reducedMotion ? 0 : 350);
      return;
    }

    let consumed = false;
    renderer.onEngineStop(() => {
      if (consumed || !this.layoutFitIsCurrent(renderer, sequence)) return;
      consumed = true;
      this.fitAfterSceneCommit(renderer, sequence, 350);
    });
  }

  private fitSmall(r:ForceGraph3DInstance){
    const fixed=this.graph?.nodes;
    if(!fixed?.length||!fixed.every(n=>n.position?.fixed))return false;
    const h=Math.max(1,r.height()),w=Math.max(1,r.width());
    const fov=(r.camera() as any).fov||50;
    const z=Math.max(120,Math.max(...fixed.map(n=>{
      const p=n.position!;
      return p.z+Math.max((Math.abs(p.x)+36)*h/w,Math.abs(p.y)+35)/Math.tan(fov*Math.PI/360);
    })));
    r.cameraPosition({x:0,y:0,z},{x:0,y:0,z:0},0);return true;
  }
  private fitAfterSceneCommit(
    renderer: ForceGraph3DInstance,
    sequence: number,
    transitionDuration: number,
  ): void {
    this.afterAnimationFrames(renderer, sequence, 2, () => {
      if(this.fitSmall(renderer))return;
      renderer.zoomToFit(transitionDuration, Math.min(70, renderer.height()*.18, renderer.width()*.18));
    });
  }

  private afterAnimationFrames(
    renderer: ForceGraph3DInstance,
    sequence: number,
    remaining: number,
    action: () => void,
  ): void {
    if (!this.layoutFitIsCurrent(renderer, sequence)) return;
    this.cancelLayoutFitFrame = this.requestFrame(() => {
      this.cancelLayoutFitFrame = null;
      if (!this.layoutFitIsCurrent(renderer, sequence)) return;
      if (remaining > 1) {
        this.afterAnimationFrames(renderer, sequence, remaining - 1, action);
      } else {
        action();
      }
    });
  }

  private requestFrame(callback: () => void): () => void {
    if (typeof globalThis.requestAnimationFrame === 'function') {
      const handle = globalThis.requestAnimationFrame(() => callback());
      return () => globalThis.cancelAnimationFrame?.(handle);
    }
    const handle = globalThis.setTimeout(callback, 0);
    return () => globalThis.clearTimeout(handle);
  }

  private cancelPendingLayoutFit(): number {
    this.layoutFitSequence += 1;
    this.cancelLayoutFitFrame?.();
    this.cancelLayoutFitFrame = null;
    return this.layoutFitSequence;
  }

  private layoutFitIsCurrent(renderer: ForceGraph3DInstance, sequence: number): boolean {
    return !this.destroyed
      && renderer === this.renderer
      && sequence === this.layoutFitSequence;
  }

  private normalisedLimit(value: number | null): number | null {
    if (value === null || value === undefined || !Number.isFinite(value) || value <= 0) return null;
    return Math.floor(value);
  }

  private exceedsConfiguredLimit(): boolean {
    if (!this.graph) return false;
    const nodeLimit = this.normalisedLimit(this.nodeRenderLimit);
    const edgeLimit = this.normalisedLimit(this.edgeRenderLimit);
    return Boolean(
      (nodeLimit && this.graph.nodes.length > nodeLimit)
      || (edgeLimit && this.graph.edges.length > edgeLimit),
    );
  }

  private renderGraph(): RenderGraph | null {
    this.limitExceeded = null;
    if (!this.graph) return null;
    const nodeLimit = this.normalisedLimit(this.nodeRenderLimit);
    const edgeLimit = this.normalisedLimit(this.edgeRenderLimit);
    if (!this.exceedsConfiguredLimit() || this.limitStrategy === 'none') return this.graph;

    if (this.limitStrategy === 'reject') {
      this.limitExceeded = {
        nodeCount: this.graph.nodes.length,
        edgeCount: this.graph.edges.length,
        nodeLimit,
        edgeLimit,
      };
      return null;
    }

    const degree = new Map<string, number>();
    const neighbours = new Map<string, Set<string>>();
    for (const edge of this.graph.edges) {
      degree.set(edge.sourceId, (degree.get(edge.sourceId) ?? 0) + 1);
      degree.set(edge.targetId, (degree.get(edge.targetId) ?? 0) + 1);
      if (!neighbours.has(edge.sourceId)) neighbours.set(edge.sourceId, new Set());
      if (!neighbours.has(edge.targetId)) neighbours.set(edge.targetId, new Set());
      neighbours.get(edge.sourceId)!.add(edge.targetId);
      neighbours.get(edge.targetId)!.add(edge.sourceId);
    }

    let nodes = [...this.graph.nodes];
    if (nodeLimit && nodes.length > nodeLimit) {
      const selected = new Map<string, RenderGraphNode>();
      const focusNodeId = this.effectiveFocusedNodeId();
      if (focusNodeId) {
        const anchor = this.nodeMap.get(focusNodeId);
        if (anchor) selected.set(anchor.id, anchor);
        for (const neighbourId of neighbours.get(focusNodeId) ?? []) {
          const neighbour = this.nodeMap.get(neighbourId);
          if (neighbour && selected.size < nodeLimit) selected.set(neighbour.id, neighbour);
        }
      }
      for (const node of [...nodes].sort((left, right) => (
        (degree.get(right.id) ?? 0) - (degree.get(left.id) ?? 0)
        || left.id.localeCompare(right.id)
      ))) {
        if (selected.size >= nodeLimit) break;
        selected.set(node.id, node);
      }
      nodes = [...selected.values()];
    }

    const kept = new Set(nodes.map(node => node.id));
    let edges = this.graph.edges.filter(edge => kept.has(edge.sourceId) && kept.has(edge.targetId));
    if (edgeLimit && edges.length > edgeLimit) {
      const focusNodeId = this.effectiveFocusedNodeId();
      edges = [...edges].sort((left, right) => {
        const leftSelected = focusNodeId
          && (left.sourceId === focusNodeId || left.targetId === focusNodeId) ? 1 : 0;
        const rightSelected = focusNodeId
          && (right.sourceId === focusNodeId || right.targetId === focusNodeId) ? 1 : 0;
        return rightSelected - leftSelected || left.id.localeCompare(right.id);
      }).slice(0, edgeLimit);
    }
    return { nodes, edges };
  }

  private destroyRenderer(): void {
    this.cancelPendingLayoutFit();
    this.renderer?._destructor();
    this.renderer = null;
  }

  private async render(): Promise<void> {
    const sequence = ++this.renderSequence;
    this.destroyRenderer();
    this.error = '';
    this.webglUnavailable = false;
    this.reducedMotion = this.prefersReducedMotion();
    this.loading = false;

    const graph = this.renderGraph();
    if (!graph || graph.nodes.length === 0) {
      this.markForCheck();
      return;
    }

    if (this.reducedMotion && !this.isCompletelyFixed(graph)) {
      this.availabilityChange.emit(false);
      this.markForCheck();
      return;
    }

    if (!this.factory.webglAvailable()) {
      this.webglUnavailable = true;
      this.availabilityChange.emit(false);
      this.markForCheck();
      return;
    }

    this.loading = true;
    this.markForCheck();
    try {
      const renderer = await this.factory.create(this.containerRef.nativeElement);
      if (this.destroyed || sequence !== this.renderSequence) {
        renderer._destructor();
        return;
      }
      this.renderer = renderer;
      const element = this.containerRef.nativeElement;
      const width = Math.max(1, element.clientWidth || element.getBoundingClientRect().width || 800);
      const height = Math.max(1, element.clientHeight || element.getBoundingClientRect().height || 500);
      const { nodes, links } = this.rendererData(graph);

      renderer
        .width(width)
        .height(height)
        .backgroundColor('#0f172a')
        .nodeRelSize(4.2)
        .linkOpacity(0.85)
        .d3AlphaDecay(0.05)
        .d3VelocityDecay(0.4)
        .onNodeClick((node: any) => {
          const id = String(node['id']);
          if (this.nodeMap.has(id)) this.nodeSelected.emit(id);
        })
        .onLinkClick((link: any) => {
          const id = String(link['id']);
          if (this.edgeMap.has(id)) this.edgeSelected.emit(id);
        })
        .onBackgroundClick(() => {
          this.selectionCleared.emit();
        });

      this.applySimulationProfile(renderer, graph);
      renderer.graphData({ nodes, links });

      (renderer.d3Force('charge') as any)?.strength(-20);
      (renderer.d3Force('link') as any)?.distance(25);
      this.applyVisualProjection();
      this.resizeToContainer();
      this.scheduleLayoutFit(renderer, graph);
      this.availabilityChange.emit(true);
    } catch (error) {
      if (sequence !== this.renderSequence || this.destroyed) return;
      this.error = `Failed to load 3D renderer: ${error instanceof Error ? error.message : String(error)}`;
      this.availabilityChange.emit(false);
    } finally {
      if (sequence === this.renderSequence && !this.destroyed) {
        this.loading = false;
        this.markForCheck();
      }
    }
  }

  private prefersReducedMotion(): boolean {
    return typeof globalThis.matchMedia === 'function'
      && globalThis.matchMedia('(prefers-reduced-motion: reduce)').matches;
  }

  private markForCheck(): void {
    if (!this.destroyed) this.cdr.detectChanges();
  }
}
