# Configurar o VS Code para Português

Este guia explica como configurar a interface do VS Code em Português (pt-BR ou pt-PT) para este workspace.

Passos curtos:

1. Abra o VS Code com este workspace.
2. Se aparecer uma notificação de extensão recomendada, instale "Portuguese (Brazil) Language Pack" (ID: `MS-CEINTL.vscode-language-pack-pt-BR`).
3. Após instalar, abra a paleta de comandos (Ctrl+Shift+P) e execute: `Configure Display Language` → escolha `pt-BR`.
4. Reinicie o VS Code quando solicitado.

Forçar o idioma do workspace (opcional):

Se quiser forçar o idioma apenas neste workspace, crie/edite o arquivo `.vscode/locale.json` no diretório do workspace com o seguinte conteúdo:

```json
{
  "locale": "pt-BR"
}
```

Você pode criar o arquivo usando o terminal no workspace com:

```bash
mkdir -p .vscode
cat > .vscode/locale.json <<'JSON'
{
  "locale": "pt-BR"
}
JSON
```

Notas:
- A extensão `MS-CEINTL.vscode-language-pack-pt-BR` fornece a tradução pt-BR. Para pt-PT não há uma extensão oficial mantida pela Microsoft amplamente utilizada; nesse caso, você pode preferir `pt-BR` ou manter `en`.
- Se a tradução não atualizar imediatamente, reinicie o VS Code.
- Você pode reverter removendo/alterando `.vscode/locale.json` ou abrindo a paleta e escolhendo outro idioma.

Ajuda adicional:
- Para traduções de atalhos e teclas, verifique as configurações de teclado do seu sistema operacional.
- Se quiser que todos os colaboradores usem o idioma, coloque o arquivo `.vscode/locale.json` no controle de versão (git).
