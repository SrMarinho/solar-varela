import { expect, test } from '@playwright/test'

test('starts a guided bot match and resumes the lesson after reload', async ({ page }) => {
  await page.goto('/')
  await page.getByRole('button', { name: 'Aprender jogando' }).click()
  await page.getByPlaceholder('Como os outros vão te chamar').fill('Ana')
  await page.getByRole('button', { name: 'Começar tutorial' }).click()

  await expect(page.getByLabel('Tutorial')).toContainText('Escolha seu personagem')
  await page.getByRole('radio').first().click()
  await expect(page.locator('.seat__bot')).toHaveCount(2)
  await expect(page.getByLabel('Tutorial')).toContainText('Confirme que está pronto')

  await page.getByRole('button', { name: 'Estou pronto' }).click()
  await expect(page.getByLabel('Tutorial')).toContainText('Abra o caso')
  await page.getByRole('button', { name: 'Iniciar partida' }).click()

  const setup = page.getByRole('dialog', { name: 'Preparando a partida' })
  await expect(setup).toBeVisible({ timeout: 4000 })
  await page.keyboard.press('Escape')
  await expect(setup).toBeHidden({ timeout: 6000 })

  await expect(page.getByLabel('Tutorial')).toContainText('Descubra três respostas')
  await page.getByRole('button', { name: 'Entendi' }).click()
  await expect(page.getByLabel('Tutorial')).toContainText('Conheça sua mão')

  await page.reload()
  await expect(page.getByLabel('Tutorial')).toContainText('Conheça sua mão')
})
