import { expect, test } from '@playwright/test'

test('cria uma conta, abre o perfil privado e encerra a sessão', async ({ page }) => {
  const unique = Date.now().toString().slice(-8)
  const username = `Detetive_${unique}`

  await page.goto('/criar-conta')
  await page.getByLabel('E-mail').fill(`${username.toLowerCase()}@example.com`)
  await page.getByLabel('Apelido público').fill(username)
  await page.getByLabel('Senha').fill('senha-muito-segura')
  await page.getByRole('button', { name: 'Criar conta' }).click()

  await expect(page).toHaveURL(/\/perfil$/)
  await expect(page.getByRole('heading', { name: username })).toBeVisible()
  await expect(page.getByText('Nenhum caso arquivado')).toBeVisible()
  await expect(page.getByText('Confirme seu e-mail')).toBeVisible()

  await page.getByRole('button', { name: 'Sair da conta' }).click()
  await expect(page).toHaveURL(/\/$/)
  await expect(page.getByRole('button', { name: 'Entrar', exact: true })).toBeVisible()
})
