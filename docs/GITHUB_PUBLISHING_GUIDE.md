# Guia de Publicação no GitHub (PT-BR / EN)

Siga este passo a passo para publicar o repositório **EcoHome Companion** como um projeto **público na raiz do GitHub**.

---

## ⚠️ Checklist de Segurança Antes de Publicar (Obrigatório)

Antes do `git push`, confirme:
- [x] O projeto é 100% sintético/educacional — **zero** dados reais de clientes, caminhos locais pessoais ou credenciais.
- [x] O arquivo `.env` e o banco local `data/*.db` estão ignorados no `.gitignore` (apenas `.env.example` vai para o GitHub).
- [x] Todos os testes automatizados (incluindo o scanner de segredos `test_no_hardcoded_secrets_in_repository`) passaram com sucesso.

---

## Passo 1: Criar o Repositório Público no GitHub

1. Acesse [https://github.com/new](https://github.com/new).
2. **Repository name:** `ecohome-companion`
3. **Description:** `Inclusive multi-agent sustainability assistant (ages 10 to senior) built with Google ADK for household inventory, safe disposal, and CO2e reduction.`
4. **Visibility:** selecione **Public** *(necessário para clonagem pública e CI/CD)*.
5. **NÃO** marque "Add a README file", ".gitignore" ou "license" (todos já existem na raiz do projeto).
6. Clique em **Create repository**.

---

## Passo 2: Conectar e Enviar o Código para a Raiz do GitHub

No seu terminal, dentro da pasta raiz do projeto (`ecohome-companion`):

```bash
# Confira que apenas arquivos limpos estão versionados (sem .env nem .venv)
git status

# Substitua <SEU_USUARIO_GITHUB> pelo seu usuário do GitHub
git remote add origin https://github.com/<SEU_USUARIO_GITHUB>/ecohome-companion.git

# Envie a branch principal para o GitHub
git push -u origin main
```

> **Dica:** Assim que o push terminar, abra a aba **Actions** no seu repositório do GitHub para confirmar que o workflow **EcoHome Companion CI** ficou verde (`Lint`, `Mypy`, `Pytest`, `Offline Evals` e `Terraform Validate`).

---

## Passo 3: Demonstração em Vídeo (Opcional)

Se desejar publicar uma demonstração em vídeo (em inglês, 3–4 minutos), utilize o roteiro estruturado em [`docs/VIDEO_WALKTHROUGH_SCRIPT.md`](VIDEO_WALKTHROUGH_SCRIPT.md).
