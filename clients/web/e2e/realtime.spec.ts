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

test('lobby changes are pushed over websocket and survive a dropped connection', async ({ browser }) => {
  const host = await newPlayer(browser)
  const guest = await newPlayer(browser)
  const sockets: string[] = []
  // Only the game socket (Vite's HMR socket also shows up in dev).
  guest.on('websocket', (ws) => {
    if (ws.url().includes('/api/')) sockets.push(ws.url())
  })

  const code = await createRoom(host, 'Ana')
  await joinRoom(guest, code, 'Bia')
  await expect.poll(() => sockets.length).toBeGreaterThan(0)
  expect(sockets[0]).toMatch(/\/api\/matches\/[0-9a-f]{32}\/ws$/)
  expect(sockets[0]).not.toContain('token')

  // Pushed: the guest sees the host's pick without waiting for a poll.
  await host.getByRole('radio', { name: new RegExp(SUSPECTS[0]!) }).click()
  await expect(guest.getByRole('radio', { name: new RegExp(SUSPECTS[0]!) })).toHaveAttribute('aria-disabled', 'true')

  // Drop the guest's network: the banner shows, changes made meanwhile arrive after.
  await guest.context().setOffline(true)
  await guest.evaluate(() => window.dispatchEvent(new Event('offline')))
  await host.getByRole('radio', { name: new RegExp(SUSPECTS[1]!) }).click()
  await expect(guest.getByRole('status').filter({ hasText: 'Reconectando ao servidor' })).toBeVisible({
    timeout: 25_000,
  })
  await guest.context().setOffline(false)
  await guest.evaluate(() => window.dispatchEvent(new Event('online')))
  await expect(guest.getByRole('status').filter({ hasText: 'Reconectando ao servidor' })).toBeHidden({
    timeout: 20_000,
  })
  await expect(guest.getByRole('radio', { name: new RegExp(SUSPECTS[1]!) })).toHaveAttribute('aria-disabled', 'true')
  await expect(guest.getByRole('radio', { name: new RegExp(SUSPECTS[0]!) })).not.toHaveAttribute('aria-disabled', 'true')
})
