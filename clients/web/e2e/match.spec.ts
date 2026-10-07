/* Random dice and dealt cards create multiple valid server outcomes. These branches drive
   each outcome to an assertion; they do not make an assertion optional. */
/* eslint-disable playwright/no-conditional-in-test, playwright/no-conditional-expect */
import { expect, test, type Browser, type BrowserContext, type Page } from '@playwright/test'

const SUSPECTS = ['Condessa Celeste Varela', 'Coronel Otávio Brandão', 'Dr. Henrique Salles']

const contexts: BrowserContext[] = []

async function newPlayer(browser: Browser): Promise<Page> {
  const context = await browser.newContext()
  contexts.push(context)
  return context.newPage()
}

// Each player renders a WebGL board; leftover tabs from a previous test starve the next one.
test.afterEach(async () => {
  await Promise.all(contexts.splice(0).map((context) => context.close()))
})

async function createRoom(page: Page, name: string): Promise<string> {
  await page.goto('/')
  await page.getByRole('button', { name: 'Criar sala' }).click()
  await page.getByPlaceholder('Como os outros vão te chamar').fill(name)
  await page.getByRole('button', { name: 'Criar e entrar' }).click()
  const code = page.getByLabel('Código da sala')
  await expect(code).toHaveText(/^[A-Z0-9]{6}$/)
  return (await code.textContent())!.trim()
}

async function joinRoom(page: Page, code: string, name: string) {
  await page.goto('/')
  await page.getByRole('button', { name: 'Entrar com código' }).click()
  await page.getByPlaceholder('Como os outros vão te chamar').fill(name)
  await page.getByPlaceholder('ABC234').fill(code)
  await page.getByRole('button', { name: 'Entrar na sala' }).click()
  await expect(page.getByRole('heading', { name: 'Escolha seu personagem' })).toBeVisible()
}

async function pickAndReady(page: Page, suspect: string) {
  await page.getByRole('radio', { name: new RegExp(suspect) }).click()
  await expect(page.getByRole('radio', { name: new RegExp(suspect) })).toHaveAttribute('aria-checked', 'true')
  await page.getByRole('button', { name: 'Estou pronto' }).click()
  await expect(page.getByRole('button', { name: 'Cancelar pronto' })).toBeVisible()
}

async function skipSetup(page: Page) {
  const setup = page.getByRole('dialog', { name: 'Preparando a partida' })
  await setup.waitFor({ state: 'visible', timeout: 4000 }).catch(() => undefined)
  // Esc fast-forwards the animation queue (the overlay may also close by itself).
  if (await setup.isVisible().catch(() => false)) await page.keyboard.press('Escape')
  await expect(setup).toBeHidden({ timeout: 6000 })
}

async function activePage(pages: Page[]): Promise<Page> {
  for (let attempt = 0; attempt < 20; attempt++) {
    for (const page of pages) {
      if (await page.getByRole('button', { name: 'Rolar dados' }).isVisible().catch(() => false)) return page
    }
    await pages[0]!.waitForTimeout(500)
  }
  throw new Error('no active player found')
}

test('three players play a turn, keep hands private and one accuses wrongly', async ({ browser }) => {
  const host = await newPlayer(browser)
  const p2 = await newPlayer(browser)
  const p3 = await newPlayer(browser)
  const pages = [host, p2, p3]

  const code = await createRoom(host, 'Ana')
  await joinRoom(p2, code, 'Bia')
  await joinRoom(p3, code, 'Caio')

  for (const [i, page] of pages.entries()) await pickAndReady(page, SUSPECTS[i]!)

  const start = host.getByRole('button', { name: 'Iniciar partida' })
  await expect(start).not.toHaveAttribute('aria-disabled', 'true')
  await start.click()

  for (const page of pages) {
    await skipSetup(page)
    await expect(page.getByRole('button', { name: /Sua mão · 6 cartas/ })).toBeVisible()
  }

  // Hands are private and disjoint.
  const hands = await Promise.all(
    pages.map((page) =>
      page
        .getByTestId('hand').locator('[aria-label]')
        .evaluateAll((nodes) => nodes.map((n) => n.getAttribute('aria-label') ?? '')),
    ),
  )
  const all = hands.flat()
  expect(new Set(all).size).toBe(all.length)
  expect(all).toHaveLength(18)

  // Active player rolls and moves to the first offered destination.
  const active = await activePage(pages)
  await active.getByRole('button', { name: 'Rolar dados' }).click()
  const destinations = active.locator('.board__list')
  await expect(destinations).toBeVisible()
  await destinations.locator('summary').click()
  await destinations.getByRole('button').first().click()
  await expect(active.getByRole('button', { name: 'Encerrar vez' })).not.toHaveAttribute('aria-disabled', 'true')
  await active.getByRole('button', { name: 'Encerrar vez' }).click()

  const next = await activePage(pages.filter((p) => p !== active))
  await expect(next.getByRole('button', { name: 'Rolar dados' })).toBeVisible()

  // The next player accuses (wrongly, most of the time) using the typed confirmation.
  await next.evaluate(() => localStorage.setItem('sv.confirmMode', 'type'))
  await next.reload()
  await skipSetup(next)
  await next.getByRole('button', { name: 'Acusar' }).click()
  const dialog = next.getByRole('dialog', { name: 'Acusação' })
  await expect(dialog).toBeVisible()
  const pick = async (label: string) => dialog.getByRole('button', { name: new RegExp(`^${label}`) }).first().click()
  await pick('Sr. Bento Arruda')
  await pick('Bengala')
  await pick('Galeria de Retratos')
  await dialog.getByRole('button', { name: 'Continuar' }).click()
  await next.getByLabel('Digite ACUSAR para confirmar').fill('ACUSAR')
  await next.getByRole('button', { name: 'Confirmar acusação' }).click()
  await expect(next.getByRole('heading', { name: /O mistério continua|Você desvendou o mistério/ })).toBeVisible()

  await host.screenshot({ path: 'test-results/host-after.png', fullPage: false })
  await next.screenshot({ path: 'test-results/accuser-after.png', fullPage: false })
})

const ROOMS = [
  'Biblioteca',
  'Salão de Baile',
  'Estufa Tropical',
  'Adega',
  'Observatório',
  'Sala de Música',
  'Cozinha',
  'Escritório do Barão',
  'Galeria de Retratos',
]

test('suggestion is refuted privately', async ({ browser }) => {
  const pages = [await newPlayer(browser), await newPlayer(browser), await newPlayer(browser)]
  const code = await createRoom(pages[0]!, 'Ana')
  await joinRoom(pages[1]!, code, 'Bia')
  await joinRoom(pages[2]!, code, 'Caio')
  for (const [i, page] of pages.entries()) await pickAndReady(page, SUSPECTS[i]!)
  await pages[0]!.getByRole('button', { name: 'Iniciar partida' }).click()
  for (const page of pages) await skipSetup(page)

  let suggester: Page | null = null
  for (let turn = 0; turn < 15 && !suggester; turn++) {
    const active = await activePage(pages)
    await active.getByRole('button', { name: 'Rolar dados' }).click()
    const list = active.locator('.board__list')
    await expect(list).toBeVisible()
    await list.locator('summary').click()
    const first = list.getByRole('button').first()
    const label = ((await first.textContent()) ?? '').trim()
    await first.click()
    if (ROOMS.some((room) => label.startsWith(room))) {
      suggester = active
      break
    }
    await active.getByRole('button', { name: 'Encerrar vez' }).click()
  }
  expect(suggester, 'a player should reach a room within 15 turns').not.toBeNull()

  const s = suggester!
  await s.getByRole('button', { name: 'Fazer palpite' }).click()
  const panel = s.getByRole('dialog', { name: 'Quem cometeu o crime?' })
  await panel.getByRole('radio').first().click()
  await panel.getByRole('radio').nth(6).click()
  await panel.getByRole('button', { name: 'Confirmar palpite' }).click()
  await expect(panel).toBeHidden()

  // Either someone must refute (modal for exactly one player) or nobody could.
  const others = pages.filter((p) => p !== s)
  const refuterDialog = (p: Page) => p.getByRole('dialog', { name: 'Você precisa refutar' })
  const reveal = (p: Page) => p.getByRole('dialog', { name: 'Uma pista foi revelada' })
  let refuter: Page | null = null
  let autoRevealed = false
  for (let i = 0; i < 20 && !refuter; i++) {
    for (const p of others) if (await refuterDialog(p).isVisible().catch(() => false)) refuter = p
    if (!refuter && (await s.getByText('Ninguém pôde refutar.').first().isVisible().catch(() => false))) break
    // A refuter holding a single matching card shows it automatically (default setting).
    if (!refuter && (await reveal(s).isVisible().catch(() => false))) {
      autoRevealed = true
      break
    }
    await s.waitForTimeout(500)
  }
  if (autoRevealed) {
    for (const p of others) await expect(reveal(p)).toBeHidden()
  } else if (refuter) {
    const dialog = refuterDialog(refuter)
    // Only cards that refute the suggestion are enabled.
    await dialog.locator('button.card:not([aria-disabled="true"])').first().click()
    await dialog.getByRole('button', { name: /^Mostrar/ }).click()
    await expect(s.getByRole('dialog', { name: 'Uma pista foi revelada' })).toBeVisible({ timeout: 15_000 })
    await s.screenshot({ path: 'test-results/reveal.png' })
    for (const p of others.filter((o) => o !== refuter)) {
      await expect(p.getByRole('dialog', { name: 'Uma pista foi revelada' })).toBeHidden()
    }
  } else {
    await expect(s.getByText('Ninguém pôde refutar.').first()).toBeVisible()
  }
})
