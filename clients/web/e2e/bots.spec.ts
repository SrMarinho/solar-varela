/* The scenario advances an event-driven game until the human has acted; branches respond
   to whichever legal server state is visible, rather than making conditional assertions. */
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


test('one person plays against two bots', async ({ browser }) => {
  const host = await newPlayer(browser)
  await createRoom(host, 'Ana')
  await pickAndReady(host, SUSPECTS[0]!)

  const seats = host.getByRole('heading', { name: /Jogadores · \d de 6/ })
  await host.getByRole('button', { name: 'Normal' }).click()
  await expect(seats).toHaveText('Jogadores · 2 de 6')
  await host.getByRole('button', { name: 'Fácil' }).click()
  await expect(seats).toHaveText('Jogadores · 3 de 6')
  await expect(host.locator('.seat__bot', { hasText: 'Normal' })).toBeVisible()
  await expect(host.locator('.seat__bot', { hasText: 'Fácil' })).toBeVisible()
  await host.screenshot({ path: 'test-results/lobby-bots.png' })

  const start = host.getByRole('button', { name: 'Iniciar partida' })
  await expect(start).not.toHaveAttribute('aria-disabled', 'true')
  await start.click()
  await skipSetup(host)

  // Play a few of my turns; the bots move, suggest and refute on their own.
  const refute = host.getByRole('dialog', { name: 'Você precisa refutar' })
  const roll = host.getByRole('button', { name: 'Rolar dados' })
  let myTurns = 0
  for (let i = 0; i < 120 && myTurns < 2; i++) {
    if (await refute.isVisible().catch(() => false)) {
      await refute.locator('button.card:not([aria-disabled="true"])').first().click()
      await refute.getByRole('button', { name: /^Mostrar/ }).click()
      continue
    }
    if (await roll.isVisible().catch(() => false)) {
      await roll.click()
      const list = host.locator('.board__list')
      await expect(list).toBeVisible()
      await list.locator('summary').click()
      await list.getByRole('button').first().click()
      const end = host.getByRole('button', { name: 'Encerrar vez' })
      await expect(end).not.toHaveAttribute('aria-disabled', 'true')
      await end.click()
      myTurns += 1
      continue
    }
    if (await host.getByRole('heading', { name: /O mistério|desvendou|venceu/ }).isVisible().catch(() => false)) break
    await host.waitForTimeout(500)
  }
  const log = host.getByRole('log').or(host.locator('.log'))
  await expect(host.getByText(/Bot · \S+ tirou \d+/).first()).toBeVisible()
  await host.screenshot({ path: 'test-results/match-bots.png' })
  expect(myTurns > 0 || (await log.count()) > 0).toBeTruthy()
})

test('a bot plays my seat to the end and the match report opens', async ({ browser }) => {
  // Bots think 0.8–2 s per action: a three-bot match takes a couple of minutes.
  test.setTimeout(360_000)
  const host = await newPlayer(browser)
  await createRoom(host, 'Ana')
  await pickAndReady(host, SUSPECTS[0]!)
  await host.getByRole('button', { name: 'Normal' }).click()
  await host.getByRole('button', { name: 'Normal' }).click()
  const start = host.getByRole('button', { name: 'Iniciar partida' })
  await expect(start).not.toHaveAttribute('aria-disabled', 'true')
  await start.click()
  await skipSetup(host)

  await host.getByRole('button', { name: 'Deixar bot jogar' }).click()
  await expect(host.getByText('Bot jogando por você.').first()).toBeVisible()

  const result = host.getByRole('dialog', { name: /resolveu o caso|desvendou|Ninguém/ })
  await expect(result).toBeVisible({ timeout: 330_000 })
  await result.getByRole('button', { name: 'Ver relatório' }).click()

  const report = host.getByRole('dialog', { name: 'Relatório da partida' })
  await expect(report.getByRole('heading', { name: 'Mãos reveladas' })).toBeVisible()
  await expect(report.getByRole('row')).toHaveCount(4)
  await expect(report.getByText('Assumido por bot')).toBeVisible()
  await host.screenshot({ path: 'test-results/match-report.png' })
  await report.getByRole('button', { name: 'Fechar' }).last().click()
  await expect(report).toBeHidden()

  // Once the overlay is gone, the header keeps a way back to the report.
  await host.getByRole('button', { name: 'Relatório da partida' }).click()
  await expect(report.getByRole('heading', { name: 'Resumo' })).toBeVisible()
})
