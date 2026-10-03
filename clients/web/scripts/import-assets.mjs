// Imports the art pack into public/assets with ASCII kebab names and web-friendly sizes.
// Usage: ASSETS_SRC="F:/Downloads/Detetive" node scripts/import-assets.mjs
import { copyFile, mkdir, readdir, writeFile } from 'node:fs/promises'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import sharp from 'sharp'

const here = dirname(fileURLToPath(import.meta.url))
const SRC = resolve(process.env.ASSETS_SRC ?? 'F:/Downloads/Detetive')
const OUT = resolve(here, '../public/assets')
const PUBLIC = resolve(here, '../public')

const suspects = {
  celeste: 'Suspeitos/The Carmine Countess of Rio-1.png',
  otavio: 'Suspeitos/Coronel Brandão in Amber Noir-2.png',
  henrique: 'Suspeitos/Dr. Salles, Rio’s Steel-Blue Physician-3.png',
  odette: 'Suspeitos/Odette Lumière, Lavender Cabaret Singer-4.png',
  iris: 'Suspeitos/Íris Monteiro, jade secretary-5.png',
  bento: 'Suspeitos/Silver-Haired Butler in Noir Tailcoat-6.png',
}
const suspectScenes = {
  celeste: 'Suspeitos/Celeste Varela no salão de baile-1.png',
  otavio: 'Suspeitos/Coronel Brandão na adega sombria-2.png',
  henrique: 'Suspeitos/Dr. Henrique Salles na biblioteca-3.png',
  odette: 'Suspeitos/Madame Odette na sala de música-4.png',
  iris: 'Suspeitos/Íris Monteiro no escritório do barão-5.png',
  bento: 'Suspeitos/Bento Arruda e a bandeja prateada-6.png',
}
const weapons = {
  abridor: 'Armas/Abridor Art Déco sobre ardósia.png',
  arsenico: 'Armas/Frasco de veneno âmbar com caveira-2.png',
  revolver: 'Armas/Revólver de bolso em luz noir-3.png',
  cordao: 'Armas/Cordão dourado trançado em espiral-4.png',
  estatueta: 'Armas/Falcão de bronze Art Déco-5.png',
  bengala: 'Armas/Bengala de marfim do Solar Varela-6.png',
}
const weaponTokens = {
  abridor: 'Armas/1927 Art Deco Letter Opener-2.png',
  arsenico: 'Armas/1927 Amber Arsenic Bottle-4.png',
  revolver: 'Armas/Vintage 1920s Pocket Revolver-3.png',
  cordao: 'Armas/Braided tasseled curtain tieback-1.png',
  estatueta: 'Armas/Art Deco Bronze Falcon Statuette-6.png',
  bengala: 'Armas/Art Deco ivory-handled walking cane-5.png',
}
const rooms = {
  biblioteca: 'Comodos/Biblioteca Varela em sombras douradas-8.png',
  salao: 'Comodos/Salão de baile art déco-2.png',
  estufa: 'Comodos/Estufa tropical do Solar Varela-4.png',
  adega: 'Comodos/Adega art déco à luz âmbar-6.png',
  observatorio: 'Comodos/Observatório Art Déco à meia-noite-3.png',
  musica: 'Comodos/Piano à meia-noite no Solar Varela-5.png',
  cozinha: 'Comodos/Cozinha Art Déco do Solar Varela.png',
  escritorio: 'Comodos/Escritório do Barão em Sombras-7.png',
  galeria: 'Comodos/Galeria dos Retratos do Solar Varela-9.png',
  saguao: 'Comodos/Saguão Art Déco do Solar Varela-10.png',
}
const roomTiles = {
  biblioteca: 'Comodos/Biblioteca Art Déco do Solar Varela-5.png',
  salao: 'Comodos/Salão de baile do Solar Varela-1.png',
  estufa: 'Comodos/Estufa tropical do Solar Varela-3.png',
  adega: 'Comodos/Adega Varela com passagem secreta-6.png',
  observatorio: 'Comodos/Observatório art déco com telescópio-2.png',
  musica: 'Comodos/Sala de música art déco-4.png',
  cozinha: 'Comodos/Cozinha noir com passagem secreta.png',
  escritorio: 'Comodos/Escritório do Barão com Alçapão Secreto-8.png',
  galeria: 'Comodos/Galeria de retratos art déco-7.png',
  saguao: 'Comodos/Saguão central art déco com envelope-9.png',
}
const misc = {
  'backgrounds/rain-night': ['noite chuvosa.png', 1920],
  'backgrounds/tile': ['Ladrilho quadrado de pedra Art Déco.png', 512],
  'backgrounds/splash': ['solar-varela-identidade/splash/splash-cinematica.png', 1920],
  'envelope/closed': ['Envelope/Envelope noir fechado do Solar Varela-1.png', 1024],
  'envelope/open': ['Envelope/Envelope noir em abertura-2.png', 1024],
}

async function image(src, dest, width, { quality = 78, alpha = false } = {}) {
  const out = join(OUT, `${dest}.webp`)
  await mkdir(dirname(out), { recursive: true })
  await sharp(join(SRC, src))
    .resize({ width, withoutEnlargement: true })
    .webp({ quality, alphaQuality: alpha ? 90 : 100, effort: 5 })
    .toFile(out)
  return out
}

async function copyDir(from, to, filter = (f) => f.endsWith('.svg')) {
  const dir = join(SRC, from)
  await mkdir(to, { recursive: true })
  for (const entry of await readdir(dir, { withFileTypes: true })) {
    if (entry.isFile() && filter(entry.name)) await copyFile(join(dir, entry.name), join(to, entry.name))
  }
}

async function main() {
  const jobs = []
  for (const [id, src] of Object.entries(suspects)) jobs.push(image(src, `suspects/${id}`, 720))
  for (const [id, src] of Object.entries(suspectScenes)) jobs.push(image(src, `suspects/scene-${id}`, 900))
  for (const [id, src] of Object.entries(weapons)) jobs.push(image(src, `weapons/${id}`, 720))
  for (const [id, src] of Object.entries(weaponTokens))
    jobs.push(image(src, `weapons/token-${id}`, 512, { alpha: true }))
  for (const [id, src] of Object.entries(rooms)) jobs.push(image(src, `rooms/${id}`, 900))
  // Board room art keeps its transparency; trimming makes the walls meet the room rect.
  for (const [id, src] of Object.entries(roomTiles))
    jobs.push(
      sharp(join(SRC, src))
        .trim()
        .resize({ width: 768, withoutEnlargement: true })
        .webp({ quality: 80, alphaQuality: 90, effort: 5 })
        .toFile(join(OUT, `board/${id}.webp`)),
    )
  for (const [dest, [src, width]] of Object.entries(misc)) jobs.push(image(src, dest, width))
  // Corridor tile: trim the transparent margin so it fills one board square exactly.
  jobs.push(
    sharp(join(SRC, 'Ladrilho quadrado de pedra Art Déco.png'))
      .trim()
      .resize(128, 128, { fit: 'fill' })
      .webp({ quality: 82, effort: 5 })
      .toFile(join(OUT, 'board/corridor-tile.webp')),
  )
  await Promise.all(jobs)

  const ui = join(OUT, 'ui')
  for (const sub of ['board', 'cards', 'deco', 'dice', 'empty', 'pawns'])
    await copyDir(`solar-varela-complementos/${sub}`, join(ui, sub))
  for (const sub of ['rooms', 'suspects', 'weapons'])
    await copyDir(`solar-varela-complementos/icons/${sub}`, join(ui, 'icons', sub))
  await copyDir('solar-varela-identidade/logos', join(OUT, 'brand'))
  await copyDir('solar-varela-identidade/icons/web', PUBLIC, (f) => /\.(svg|png|ico)$/.test(f))
  await copyDir('solar-varela-identidade/icons/pwa', join(PUBLIC, 'pwa'), (f) => f.endsWith('.png'))
  await copyFile(join(SRC, 'solar-varela-ui-icons/sprite.svg'), join(PUBLIC, 'icons-sprite.svg'))

  const manifest = {
    name: 'O Caso do Solar Varela',
    short_name: 'Solar Varela',
    lang: 'pt-BR',
    start_url: '/',
    scope: '/',
    display: 'standalone',
    background_color: '#0E0F12',
    theme_color: '#0E0F12',
    icons: [
      { src: '/pwa/icon-maskable-192.png', sizes: '192x192', type: 'image/png', purpose: 'maskable' },
      { src: '/pwa/icon-maskable-512.png', sizes: '512x512', type: 'image/png', purpose: 'maskable' },
      { src: '/pwa/icon-192.png', sizes: '192x192', type: 'image/png', purpose: 'any' },
      { src: '/pwa/icon-512.png', sizes: '512x512', type: 'image/png', purpose: 'any' },
    ],
  }
  await writeFile(join(PUBLIC, 'manifest.webmanifest'), JSON.stringify(manifest, null, 2))
  console.log(`Assets imported into ${OUT}`)
}

main().catch((error) => {
  console.error(error)
  process.exit(1)
})
