import { gsap } from 'gsap'
import { GlowFilter } from 'pixi-filters'
import { Viewport } from 'pixi-viewport'
import {
  Application,
  Assets,
  Container,
  Graphics,
  Sprite,
  Text,
  type FederatedPointerEvent,
  type Texture,
} from 'pixi.js'

import type { Catalog } from '@/api/types'

import { isRoomKey, roomOf, tileOf, type PosKey } from './positions'

type BoardOut = Catalog['board']
type Rect = { x: number; y: number; w: number; h: number }

export const TILE = 40
/** Gap between the room rect and its art, so the floor tiles frame each room. */
const ROOM_INSET = 2
/** Wall thickness of the room art, as a fraction of its size. */
const WALL_RATIO = 0.065
const WALL_COLOR = 0x15171c
const PAWN = 34
/** A pawn pointed at from the players list grows by this much. */
const SPOT_SCALE = 1.3
/** Weapon token: the icon sits on an ivory disc with a gold ring so it reads over any floor. */
const WEAPON = 38
const WEAPON_ICON = 32
const WEAPON_DISC = 0xf3efe6

export interface BoardColors {
  bg: number
  corridor: number
  corridorLine: number
  border: number
  text: number
  accent: number
  muted: number
}

export interface BoardSnapshot {
  pawns: Record<string, PosKey>
  weapons: Record<string, PosKey>
  reachable: Map<PosKey, PosKey[]>
  activeSuspect: string | null
  mySuspect: string | null
  inactiveSuspects: Set<string>
  roomNames: Record<string, string>
  /** Pieces with a queued animation: do not snap them to their final position yet. */
  pending: Set<string>
}

export interface BoardCallbacks {
  onSelect(dest: PosKey): void
  onHover(dest: PosKey | null): void
}

const SUSPECT_ORDER = ['celeste', 'otavio', 'henrique', 'odette', 'iris', 'bento']
const WEAPON_ORDER = ['abridor', 'arsenico', 'revolver', 'cordao', 'estatueta', 'bengala']
const SUSPECT_COLORS: Record<string, number> = {
  celeste: 0xc2415a,
  otavio: 0xe0b04a,
  henrique: 0x3e8fb0,
  odette: 0x9a6bc4,
  iris: 0x4fb286,
  bento: 0x9aa0a8,
}

export function readColors(): BoardColors {
  const css = getComputedStyle(document.documentElement)
  const hex = (name: string) => Number.parseInt(css.getPropertyValue(name).trim().slice(1), 16) || 0
  return {
    bg: hex('--surface-1'),
    corridor: hex('--surface-3'),
    corridorLine: hex('--border'),
    border: hex('--border-strong'),
    text: hex('--text'),
    accent: hex('--accent'),
    muted: hex('--text-muted'),
  }
}

/**
 * Pixi board, isolated from Vue. It only draws what it is given (snapshot from the
 * server projection) and reports clicks; it never decides whether a move is legal.
 */
export class BoardRenderer {
  private app = new Application()
  private viewport!: Viewport
  private world = new Container()
  private tilesLayer = new Graphics()
  /** Corridor squares: sprites sharing one texture, cached as a single texture. */
  private corridorLayer = new Container()
  private startsLayer = new Graphics()
  private roomsLayer = new Container()
  private highlightLayer = new Graphics()
  private pathLayer = new Graphics()
  private focusLayer = new Graphics()
  /** Under the pawns: the ring of a pawn pointed at from the players list. */
  private spotLayer = new Container()
  private spotSuspect: string | null = null
  private spotRing: Container | null = null
  private spotTween: gsap.core.Animation | null = null
  private weaponsLayer = new Container()
  private pawnsLayer = new Container()
  private pawnSprites = new Map<string, Sprite>()
  private weaponSprites = new Map<string, Container>()
  private roomFrames = new Map<string, Graphics>()
  private textures = new Map<string, Texture>()
  private snapshot: BoardSnapshot | null = null
  private hovered: PosKey | null = null
  private focused: PosKey | null = null
  private animating = new Set<string>()
  private tweens = new Set<gsap.core.Animation>()
  private destroyed = false
  private ready = false
  private namesDrawn = false
  private cameraMode: 'overview' | 'follow' = 'follow'
  private followed: string | null = null
  private followedKey: string | null = null

  constructor(
    private readonly host: HTMLElement,
    private readonly board: BoardOut,
    private colors: BoardColors,
    private readonly callbacks: BoardCallbacks,
    private reducedMotion: boolean,
  ) {}

  get worldWidth() {
    return this.board.width * TILE
  }

  get worldHeight() {
    return this.board.height * TILE
  }

  async init(): Promise<void> {
    await this.app.init({
      resizeTo: this.host,
      backgroundAlpha: 0,
      antialias: true,
      autoDensity: true,
      resolution: Math.min(window.devicePixelRatio || 1, 2),
    })
    if (this.destroyed) {
      this.app.destroy(true)
      return
    }
    this.app.canvas.setAttribute('aria-hidden', 'true')
    this.host.appendChild(this.app.canvas)

    this.viewport = new Viewport({
      screenWidth: this.host.clientWidth,
      screenHeight: this.host.clientHeight,
      worldWidth: this.worldWidth,
      worldHeight: this.worldHeight,
      events: this.app.renderer.events,
    })
    this.viewport.drag().pinch().wheel({ smooth: 4 }).decelerate({ friction: 0.9 })
    this.viewport.clampZoom({ minScale: 0.3, maxScale: 2.5 })
    // Keep the camera over the board (no empty void when zoomed on an edge pawn).
    this.viewport.clamp({
      left: -TILE / 2,
      top: -TILE / 2,
      right: this.worldWidth + TILE / 2,
      bottom: this.worldHeight + TILE / 2,
      underflow: 'center',
    })
    this.app.stage.addChild(this.viewport)
    this.viewport.addChild(this.world)

    await Promise.all([this.loadTextures(), document.fonts?.ready])
    if (this.destroyed) return

    this.highlightLayer.filters = [
      new GlowFilter({
        distance: 12,
        outerStrength: 1.6,
        innerStrength: 0,
        color: this.colors.accent,
        quality: 0.3,
      }),
    ]
    this.world.addChild(
      this.tilesLayer,
      this.corridorLayer,
      this.startsLayer,
      this.roomsLayer,
      this.highlightLayer,
      this.pathLayer,
      this.focusLayer,
      this.weaponsLayer,
      this.spotLayer,
      this.pawnsLayer,
    )
    this.app.ticker.add(this.followSpot)
    this.drawStatic()
    this.bindPointer()
    this.app.renderer.on('resize', (w: number, h: number) => {
      this.viewport.resize(w, h, this.worldWidth, this.worldHeight)
      this.applyCamera(false)
    })
    this.ready = true
    this.drawSpotlight()
    if (this.snapshot) this.update(this.snapshot)
    this.applyCamera(false)
  }

  private async loadTextures() {
    const urls: Record<string, string> = {}
    for (const room of [...Object.keys(this.board.rooms), 'saguao'])
      urls[`room:${room}`] = `/assets/board/${room}.webp`
    for (const s of SUSPECT_ORDER)
      for (const state of ['default', 'active', 'inactive'])
        urls[`pawn:${s}:${state}`] = `/assets/ui/pawns/${s}-${state}.svg`
    for (const w of WEAPON_ORDER) urls[`weapon:${w}`] = `/assets/weapons/token-${w}.webp`
    urls['corridor'] = '/assets/board/corridor-tile.webp'
    await Promise.all(
      Object.entries(urls).map(async ([key, src]) => {
        try {
          const texture = await Assets.load<Texture>({ src, data: { resolution: 3 } })
          this.textures.set(key, texture)
        } catch {
          /* missing art falls back to plain shapes */
        }
      }),
    )
  }

  // -- geometry ------------------------------------------------------------
  private roomRect(room: string): Rect {
    const r = this.board.rooms[room]!
    return { x: r.x * TILE, y: r.y * TILE, w: r.w * TILE, h: r.h * TILE }
  }

  private center(key: PosKey, kind: 'pawn' | 'weapon' = 'pawn', id = ''): { x: number; y: number } {
    const room = roomOf(key)
    if (!room) {
      const [x, y] = tileOf(key)
      return { x: x * TILE + TILE / 2, y: y * TILE + TILE / 2 }
    }
    const rect = this.roomRect(room)
    const order = kind === 'pawn' ? SUSPECT_ORDER : WEAPON_ORDER
    const index = Math.max(0, order.indexOf(id))
    const col = index % 3
    const row = Math.floor(index / 3)
    const cellW = rect.w / 3
    const baseY = kind === 'pawn' ? rect.y + rect.h * 0.52 : rect.y + rect.h * 0.18
    const rowH = kind === 'pawn' ? PAWN + 6 : WEAPON + 6
    return { x: rect.x + cellW * col + cellW / 2, y: baseY + row * rowH + rowH / 2 }
  }

  private keyAt(worldX: number, worldY: number): PosKey | null {
    const x = Math.floor(worldX / TILE)
    const y = Math.floor(worldY / TILE)
    for (const [room, r] of Object.entries(this.board.rooms)) {
      if (x >= r.x && x < r.x + r.w && y >= r.y && y < r.y + r.h) return `@${room}`
    }
    if (x < 0 || y < 0 || x >= this.board.width || y >= this.board.height) return null
    return `${x},${y}`
  }

  // -- static drawing --------------------------------------------------------
  private drawStatic() {
    const c = this.colors
    const g = this.tilesLayer
    g.clear()
    g.rect(-12, -12, this.worldWidth + 24, this.worldHeight + 24).fill({ color: c.bg })
    this.drawCorridor()
    const starts = this.startsLayer
    starts.clear()
    for (const [suspect, start] of Object.entries(this.board.starts)) {
      const id = SUSPECT_ORDER[Number(suspect.slice(1)) - 1] ?? ''
      const [x, y] = start
      starts.circle(x * TILE + TILE / 2, y * TILE + TILE / 2, TILE / 2 - 5).stroke({
        color: SUSPECT_COLORS[id] ?? c.accent,
        width: 2,
        alpha: 0.7,
      })
    }

    for (const child of this.roomsLayer.removeChildren()) child.destroy({ children: true })
    this.drawHall()
    for (const room of Object.keys(this.board.rooms)) this.drawRoom(room)
  }

  /** Corridor squares plus every square under rooms and hall (shows through the art). */
  private floorSquares(): [number, number][] {
    const squares: [number, number][] = [...this.board.tiles]
    for (const r of [...Object.values(this.board.rooms), this.board.hall])
      for (let x = r.x; x < r.x + r.w; x++)
        for (let y = r.y; y < r.y + r.h; y++) squares.push([x, y])
    return squares
  }

  /** Every corridor square reuses the same loaded texture (one GPU upload). */
  private drawCorridor() {
    const c = this.colors
    this.corridorLayer.cacheAsTexture(false)
    for (const child of this.corridorLayer.removeChildren()) child.destroy()
    const texture = this.textures.get('corridor')
    if (texture) {
      for (const [x, y] of this.floorSquares()) {
        const sprite = new Sprite(texture)
        sprite.position.set(x * TILE, y * TILE)
        sprite.setSize(TILE, TILE)
        this.corridorLayer.addChild(sprite)
      }
    } else {
      const g = new Graphics()
      for (const [x, y] of this.board.tiles) {
        g.rect(x * TILE + 1, y * TILE + 1, TILE - 2, TILE - 2)
          .fill({ color: c.corridor, alpha: 0.9 })
          .stroke({ color: c.corridorLine, width: 1 })
      }
      this.corridorLayer.addChild(g)
    }
    this.corridorLayer.cacheAsTexture({ resolution: 2 })
  }

  private fitSprite(texture: Texture | undefined, rect: Rect, container: Container) {
    if (!texture) return
    const sprite = new Sprite(texture)
    const scale = Math.max(rect.w / texture.width, rect.h / texture.height)
    sprite.scale.set(scale)
    sprite.anchor.set(0.5)
    sprite.position.set(rect.x + rect.w / 2, rect.y + rect.h / 2)
    const mask = new Graphics().rect(rect.x, rect.y, rect.w, rect.h).fill({ color: 0xffffff })
    sprite.mask = mask
    container.addChild(mask, sprite)
  }

  private drawHall() {
    const h = this.board.hall
    const rect = { x: h.x * TILE, y: h.y * TILE, w: h.w * TILE, h: h.h * TILE }
    const hall = new Container()
    this.fitSprite(this.textures.get('room:saguao'), rect, hall)
    const grid = new Graphics()
    for (let x = h.x; x < h.x + h.w; x++)
      for (let y = h.y; y < h.y + h.h; y++)
        grid
          .rect(x * TILE + 1, y * TILE + 1, TILE - 2, TILE - 2)
          .stroke({ color: this.colors.text, width: 1, alpha: 0.12 })
    hall.addChild(grid)
    // Same plaque as the rooms, so the hall's name stands out just as much.
    hall.addChild(this.plaque('Saguão', rect.x + rect.w / 2, rect.y + rect.h - 22))
    this.roomsLayer.addChild(hall)
  }

  private label(text: string, x: number, y: number, size = 16): Text {
    const t = new Text({
      text,
      style: {
        fontFamily: 'Bodoni Moda, Georgia, serif',
        fontSize: size,
        fontWeight: '600',
        fill: 0xf3efe6,
        dropShadow: { color: 0x000000, alpha: 0.9, blur: 4, distance: 0 },
        letterSpacing: 0.5,
      },
      resolution: 2,
    })
    t.anchor.set(0.5)
    t.position.set(x, y)
    return t
  }

  /**
   * Room art (trimmed, transparent outside its walls) stretched over the room rect.
   * The layout puts each door where the art leaves an opening, so the floor tile of a
   * door goes behind the art and only shows through that opening.
   */
  private drawRoom(room: string) {
    const rect = this.roomRect(room)
    const art = {
      x: rect.x + ROOM_INSET,
      y: rect.y + ROOM_INSET,
      w: rect.w - ROOM_INSET * 2,
      h: rect.h - ROOM_INSET * 2,
    }
    const wallX = art.w * WALL_RATIO
    const wallY = art.h * WALL_RATIO
    const container = new Container()

    container.addChild(
      new Graphics()
        .rect(art.x, art.y, art.w, wallY)
        .rect(art.x, art.y + art.h - wallY, art.w, wallY)
        .rect(art.x, art.y, wallX, art.h)
        .rect(art.x + art.w - wallX, art.y, wallX, art.h)
        .fill({ color: WALL_COLOR }),
    )

    const doors = this.drawDoorOpenings(room, rect, art, { x: wallX, y: wallY })
    container.addChild(doors.floor)

    const texture = this.textures.get(`room:${room}`)
    if (texture) {
      const sprite = new Sprite(texture)
      sprite.position.set(art.x, art.y)
      sprite.setSize(art.w, art.h)
      container.addChild(sprite)
    } else {
      container.addChild(
        new Graphics().rect(art.x, art.y, art.w, art.h).fill({ color: this.colors.corridor }),
      )
    }

    container.addChild(doors.thresholds)

    const frame = new Graphics()
    container.addChild(frame)
    this.roomFrames.set(room, frame)
    container.addChild(
      this.plaque(
        this.snapshot?.roomNames[room] ?? room,
        art.x + art.w / 2,
        art.y + art.h - wallY - 14,
      ),
    )
    this.roomsLayer.addChild(container)
  }

  /** Floor-tiled gap through the wall plus a gold threshold for each door of the room. */
  private drawDoorOpenings(room: string, rect: Rect, art: Rect, wall: { x: number; y: number }) {
    const texture = this.textures.get('corridor')
    const floor = new Container()
    const thresholds = new Graphics()
    const pad = 6
    const r = this.board.rooms[room]!
    for (const door of this.board.doors) {
      if (door.room !== room) continue
      let gap: Rect
      let line: [number, number, number, number]
      if (door.x === r.x - 1 || door.x === r.x + r.w) {
        const left = door.x === r.x - 1
        const y = door.y * TILE + pad
        gap = {
          x: left ? rect.x : art.x + art.w - wall.x - 2,
          y,
          w: wall.x + ROOM_INSET + 2,
          h: TILE - pad * 2,
        }
        const edge = left ? rect.x : rect.x + rect.w
        line = [edge, y, edge, y + gap.h]
      } else {
        const top = door.y === r.y - 1
        const x = door.x * TILE + pad
        gap = {
          x,
          y: top ? rect.y : art.y + art.h - wall.y - 2,
          w: TILE - pad * 2,
          h: wall.y + ROOM_INSET + 2,
        }
        const edge = top ? rect.y : rect.y + rect.h
        line = [x, edge, x + gap.w, edge]
      }
      if (texture) {
        const tile = new Sprite(texture)
        tile.position.set(gap.x, gap.y)
        tile.setSize(gap.w, gap.h)
        floor.addChild(tile)
      } else {
        floor.addChild(
          new Graphics().rect(gap.x, gap.y, gap.w, gap.h).fill({ color: this.colors.corridor }),
        )
      }
      thresholds
        .moveTo(line[0], line[1])
        .lineTo(line[2], line[3])
        .stroke({ color: this.colors.accent, width: 3, alpha: 0.95 })
    }
    return { floor, thresholds }
  }

  /** Room name on a dark art-deco plaque inside the room. */
  private plaque(text: string, x: number, y: number): Container {
    const plaque = new Container()
    const label = this.label(text, 0, 0, 13)
    const w = label.width + 18
    const h = label.height + 6
    plaque.addChild(
      new Graphics()
        .roundRect(-w / 2, -h / 2, w, h, 4)
        .fill({ color: WALL_COLOR, alpha: 0.82 })
        .stroke({ color: this.colors.accent, width: 1, alpha: 0.8 }),
      label,
    )
    plaque.position.set(x, y)
    return plaque
  }

  // -- dynamic ---------------------------------------------------------------
  update(snapshot: BoardSnapshot) {
    this.snapshot = snapshot
    if (!this.ready) return
    if (!this.namesDrawn) {
      this.drawStatic()
      this.namesDrawn = true
    }
    this.drawRoomStates()
    this.drawHighlights()
    this.syncPieces()
    this.trackFollowed()
  }

  /** Camera follows the pawn when it settles somewhere new (after its animation). */
  private trackFollowed() {
    const key = this.followed ? this.snapshot?.pawns[this.followed] : undefined
    if (!key || key === this.followedKey) return
    if (this.followed && this.isBusy(`pawn:${this.followed}`)) return
    this.followedKey = key
    if (this.cameraMode === 'follow') this.recenterOnFollowed(true)
  }

  private drawRoomStates() {
    const s = this.snapshot!
    const myRoom = s.mySuspect ? roomOf(s.pawns[s.mySuspect] ?? '') : null
    for (const [room, frame] of this.roomFrames) {
      const rect = this.roomRect(room)
      frame.clear()
      const reachable = s.reachable.has(`@${room}`)
      const mine = room === myRoom
      frame.rect(rect.x + 1, rect.y + 1, rect.w - 2, rect.h - 2).stroke({
        color: mine || reachable ? this.colors.accent : this.colors.border,
        width: mine ? 3 : reachable ? 2 : 1,
      })
      if (mine)
        frame.rect(rect.x, rect.y, rect.w, rect.h).fill({ color: this.colors.accent, alpha: 0.06 })
    }
  }

  private drawHighlights() {
    const s = this.snapshot!
    const g = this.highlightLayer
    g.clear()
    for (const key of s.reachable.keys()) {
      if (isRoomKey(key)) continue
      const [x, y] = tileOf(key)
      g.rect(x * TILE + 3, y * TILE + 3, TILE - 6, TILE - 6)
        .fill({ color: this.colors.accent, alpha: 0.16 })
        .stroke({ color: this.colors.accent, width: 1.5, alpha: 0.9 })
    }
    this.drawPath()
    this.drawFocus()
  }

  private drawPath() {
    const g = this.pathLayer
    g.clear()
    const target = this.hovered ?? this.focused
    const path = target ? this.snapshot?.reachable.get(target) : undefined
    if (!path) return
    for (const key of path) {
      const { x, y } = isRoomKey(key) ? this.roomCenter(key) : this.center(key)
      g.circle(x, y, key === target ? 9 : 5).fill({
        color: this.colors.accent,
        alpha: key === target ? 1 : 0.75,
      })
    }
  }

  private roomCenter(key: PosKey) {
    const rect = this.roomRect(roomOf(key)!)
    return { x: rect.x + rect.w / 2, y: rect.y + rect.h / 2 }
  }

  private drawFocus() {
    const g = this.focusLayer
    g.clear()
    if (!this.focused) return
    if (isRoomKey(this.focused)) {
      const r = this.roomRect(roomOf(this.focused)!)
      g.rect(r.x - 3, r.y - 3, r.w + 6, r.h + 6).stroke({ color: this.colors.accent, width: 3 })
    } else {
      const [x, y] = tileOf(this.focused)
      g.rect(x * TILE - 2, y * TILE - 2, TILE + 4, TILE + 4).stroke({
        color: this.colors.accent,
        width: 3,
      })
    }
  }

  setFocus(key: PosKey | null) {
    this.focused = key
    if (!this.ready) return
    this.drawPath()
    this.drawFocus()
    if (key) {
      const point = isRoomKey(key) ? this.roomCenter(key) : this.center(key)
      this.viewport.animate({ position: point, time: this.reducedMotion ? 0 : 250 })
    }
  }

  /**
   * Points out one pawn (hovering its player): a ring in the suspect's colour that keeps
   * breathing under it and a slightly bigger pawn. Unlike the turn highlight (gold pawn
   * art), it is temporary and coloured per suspect.
   */
  setSpotlight(suspect: string | null) {
    if (suspect === this.spotSuspect) return
    this.spotSuspect = suspect
    if (this.ready) this.drawSpotlight()
  }

  private drawSpotlight() {
    this.spotTween?.kill()
    this.spotTween = null
    this.spotRing?.destroy({ children: true })
    this.spotRing = null
    for (const [id, sprite] of this.pawnSprites) {
      const size = id === this.spotSuspect ? (PAWN + 8) * SPOT_SCALE : PAWN + 8
      sprite.width = sprite.height = size
    }
    const suspect = this.spotSuspect
    const sprite = suspect ? this.pawnSprites.get(suspect) : undefined
    if (!suspect || !sprite) return
    const color = SUSPECT_COLORS[suspect] ?? this.colors.accent
    const r = PAWN * 0.95
    const ring = new Container()
    ring.addChild(
      new Graphics().circle(0, 0, r).fill({ color, alpha: 0.28 }),
      new Graphics().circle(0, 0, r).stroke({ color, width: 4 }),
      new Graphics().circle(0, 0, r + 9).stroke({ color, width: 2, alpha: 0.7 }),
    )
    ring.position.set(sprite.x, sprite.y)
    this.spotLayer.addChild(ring)
    this.spotRing = ring
    // The pawn rises above its neighbours while pointed at.
    this.pawnsLayer.setChildIndex(sprite, this.pawnsLayer.children.length - 1)
    if (this.reducedMotion) return
    this.spotTween = gsap
      .timeline({ repeat: -1, yoyo: true })
      .fromTo(
        ring.scale,
        { x: 0.9, y: 0.9 },
        { x: 1.15, y: 1.15, duration: 0.6, ease: 'sine.inOut' },
      )
      .fromTo(ring, { alpha: 1 }, { alpha: 0.55, duration: 0.6, ease: 'sine.inOut' }, '<')
  }

  /** The ring rides along while the pawn slides. */
  private followSpot = () => {
    const sprite = this.spotSuspect ? this.pawnSprites.get(this.spotSuspect) : undefined
    if (sprite && this.spotRing) this.spotRing.position.set(sprite.x, sprite.y)
  }

  private pawnTexture(suspect: string) {
    const s = this.snapshot!
    const state = s.inactiveSuspects.has(suspect)
      ? 'inactive'
      : s.activeSuspect === suspect
        ? 'active'
        : 'default'
    return this.textures.get(`pawn:${suspect}:${state}`)
  }

  private syncPieces() {
    const s = this.snapshot!
    for (const [suspect, key] of Object.entries(s.pawns)) {
      let sprite = this.pawnSprites.get(suspect)
      if (!sprite) {
        sprite = new Sprite(this.pawnTexture(suspect))
        sprite.anchor.set(0.5)
        sprite.width = sprite.height = PAWN + 8
        const { x, y } = this.center(key, 'pawn', suspect)
        sprite.position.set(x, y)
        this.pawnSprites.set(suspect, sprite)
        this.pawnsLayer.addChild(sprite)
      }
      const texture = this.pawnTexture(suspect)
      if (texture && sprite.texture !== texture) {
        sprite.texture = texture
        sprite.width = sprite.height = (PAWN + 8) * (suspect === this.spotSuspect ? SPOT_SCALE : 1)
      }
      sprite.alpha = s.inactiveSuspects.has(suspect) ? 0.6 : 1
      if (!this.isBusy(`pawn:${suspect}`)) this.settle(sprite, this.center(key, 'pawn', suspect))
    }
    for (const [weapon, key] of Object.entries(s.weapons)) {
      let sprite = this.weaponSprites.get(weapon)
      if (!sprite) {
        sprite = this.weaponToken(weapon)
        const { x, y } = this.center(key, 'weapon', weapon)
        sprite.position.set(x, y)
        this.weaponSprites.set(weapon, sprite)
        this.weaponsLayer.addChild(sprite)
      }
      if (!this.isBusy(`weapon:${weapon}`)) this.settle(sprite, this.center(key, 'weapon', weapon))
    }
  }

  private weaponToken(weapon: string): Container {
    const token = new Container()
    const r = WEAPON / 2
    token.addChild(
      new Graphics().circle(0, 3, r).fill({ color: 0x000000, alpha: 0.45 }),
      new Graphics()
        .circle(0, 0, r)
        .fill({ color: WEAPON_DISC })
        .stroke({ color: this.colors.accent, width: 2.5 }),
    )
    const icon = new Sprite(this.textures.get(`weapon:${weapon}`))
    icon.anchor.set(0.5)
    icon.scale.set(WEAPON_ICON / Math.max(icon.texture.width, icon.texture.height, 1))
    token.addChild(icon)
    return token
  }

  /** A gold ring that swells and fades around a weapon that just landed in a room. */
  private pulse(token: Container) {
    if (this.reducedMotion) return
    const ring = new Graphics()
      .circle(0, 0, WEAPON / 2)
      .stroke({ color: this.colors.accent, width: 3 })
    token.addChildAt(ring, 0)
    const timeline = gsap
      .timeline({ repeat: 2, onComplete: () => ring.destroy() })
      .fromTo(ring.scale, { x: 1, y: 1 }, { x: 1.8, y: 1.8, duration: 0.8, ease: 'power2.out' })
      .fromTo(ring, { alpha: 1 }, { alpha: 0, duration: 0.8, ease: 'power2.out' }, '<')
    this.track(timeline)
  }

  private isBusy(id: string) {
    return this.animating.has(id) || !!this.snapshot?.pending.has(id)
  }

  private settle(sprite: Container, to: { x: number; y: number }) {
    if (Math.abs(sprite.x - to.x) < 0.5 && Math.abs(sprite.y - to.y) < 0.5) return
    if (this.reducedMotion) {
      sprite.position.set(to.x, to.y)
      return
    }
    this.track(gsap.to(sprite, { x: to.x, y: to.y, duration: 0.25, ease: 'power2.out' }))
  }

  private track(tween: gsap.core.Animation) {
    this.tweens.add(tween)
    tween.eventCallback('onComplete', () => this.tweens.delete(tween))
    return tween
  }

  /** Pawn slides tile by tile (design system: no elastic jumps). */
  async animatePawnPath(suspect: string, path: PosKey[]): Promise<void> {
    const sprite = this.pawnSprites.get(suspect)
    if (!sprite || !path.length || this.reducedMotion) return
    const id = `pawn:${suspect}`
    this.animating.add(id)
    const timeline = gsap.timeline()
    for (const key of path) {
      const point = this.center(key, 'pawn', suspect)
      timeline.to(sprite, { x: point.x, y: point.y, duration: 0.14, ease: 'power1.inOut' })
    }
    this.track(timeline)
    await timeline.then()
    this.animating.delete(id)
  }

  /** Summoned pieces fly to the room of the suggestion. */
  async animateFly(kind: 'pawn' | 'weapon', id: string, to: PosKey): Promise<void> {
    const sprite = kind === 'pawn' ? this.pawnSprites.get(id) : this.weaponSprites.get(id)
    if (!sprite || this.reducedMotion) return
    const key = `${kind}:${id}`
    this.animating.add(key)
    const point = this.center(to, kind, id)
    const timeline = gsap
      .timeline()
      .to(sprite.scale, { x: sprite.scale.x * 1.35, y: sprite.scale.y * 1.35, duration: 0.15 })
      .to(sprite, { x: point.x, y: point.y, duration: 0.6, ease: 'power3.inOut' }, '<')
      .to(sprite.scale, { x: sprite.scale.x, y: sprite.scale.y, duration: 0.2 }, '-=0.2')
    this.track(timeline)
    await timeline.then()
    this.animating.delete(key)
    if (kind === 'weapon') this.pulse(sprite)
  }

  skip() {
    for (const tween of this.tweens) tween.progress(1)
    this.tweens.clear()
    this.animating.clear()
    if (this.snapshot && this.ready) this.syncPieces()
  }

  setHovered(key: PosKey | null) {
    if (this.hovered === key) return
    this.hovered = key
    if (this.ready) this.drawPath()
  }

  private bindPointer() {
    this.viewport.on('clicked', (event: { world: { x: number; y: number } }) => {
      const key = this.keyAt(event.world.x, event.world.y)
      if (key && this.snapshot?.reachable.has(key)) this.callbacks.onSelect(key)
    })
    this.viewport.on('pointermove', (event: FederatedPointerEvent) => {
      const point = this.viewport.toWorld(event.global)
      const key = this.keyAt(point.x, point.y)
      const dest = key && this.snapshot?.reachable.has(key) ? key : null
      this.app.canvas.style.cursor = dest ? 'pointer' : 'grab'
      if (dest !== this.hovered) {
        this.setHovered(dest)
        this.callbacks.onHover(dest)
      }
    })
  }

  // -- camera ------------------------------------------------------------------
  private overviewScale() {
    const margin = TILE
    return Math.min(
      this.viewport.screenWidth / (this.worldWidth + margin),
      this.viewport.screenHeight / (this.worldHeight + margin),
    )
  }

  private moveCamera(x: number, y: number, scale: number, animate: boolean) {
    const time = animate && !this.reducedMotion ? 450 : 0
    if (time === 0) {
      this.viewport.setZoom(scale, true)
      this.viewport.moveCenter(x, y)
      return
    }
    this.viewport.animate({ position: { x, y }, scale, time, ease: 'easeInOutSine' })
  }

  /** Whole board, centered. */
  showOverview(animate = true) {
    this.cameraMode = 'overview'
    if (!this.viewport) return
    this.moveCamera(this.worldWidth / 2, this.worldHeight / 2, this.overviewScale(), animate)
  }

  /** Close-up on a pawn; keeps following it while in this mode. */
  followPawn(suspect: string | null, animate = true) {
    this.cameraMode = 'follow'
    this.followed = suspect
    this.recenterOnFollowed(animate)
  }

  setFollowed(suspect: string | null) {
    const changed = this.followed !== suspect
    this.followed = suspect
    this.followedKey = suspect ? (this.snapshot?.pawns[suspect] ?? null) : null
    if (changed && this.cameraMode === 'follow') this.recenterOnFollowed(true)
  }

  get mode() {
    return this.cameraMode
  }

  private recenterOnFollowed(animate: boolean) {
    if (!this.viewport || !this.ready) return
    const key = this.followed ? this.snapshot?.pawns[this.followed] : undefined
    if (!this.followed || !key) {
      this.showOverview(animate)
      this.cameraMode = 'follow'
      return
    }
    const point = isRoomKey(key) ? this.roomCenter(key) : this.center(key, 'pawn', this.followed)
    const scale = Math.min(1.2, this.overviewScale() * 1.3)
    this.moveCamera(point.x, point.y, scale, animate)
  }

  private applyCamera(animate: boolean) {
    if (this.cameraMode === 'follow') this.recenterOnFollowed(animate)
    else this.showOverview(animate)
  }

  fit() {
    this.showOverview()
  }

  zoom(factor: number) {
    this.viewport?.zoomPercent(factor, true)
  }

  centerOn(suspect: string) {
    this.followPawn(suspect)
  }

  setTheme(colors: BoardColors) {
    this.colors = colors
    if (!this.ready) return
    this.highlightLayer.filters = [
      new GlowFilter({
        distance: 12,
        outerStrength: 1.6,
        innerStrength: 0,
        color: colors.accent,
        quality: 0.3,
      }),
    ]
    this.drawStatic()
    if (this.snapshot) this.update(this.snapshot)
  }

  setReducedMotion(value: boolean) {
    this.reducedMotion = value
  }

  destroy() {
    this.destroyed = true
    this.spotTween?.kill()
    for (const tween of this.tweens) tween.kill()
    this.tweens.clear()
    if (this.ready) this.app.destroy(true, { children: true })
  }
}
