<p align="center">
  <img src="https://img.shields.io/github/license/jalinrabbeyalbion/v18?style=for-the-badge" alt="License" />
  <img src="https://img.shields.io/badge/version-19.0.0-blue?style=for-the-badge" alt="Version" />
  <img src="https://img.shields.io/badge/discord.py-2.6.3-7289da?style=for-the-badge&logo=discord&logoColor=white" alt="Discord.py" />
  <img src="https://img.shields.io/badge/python-3.11-3776ab?style=for-the-badge&logo=python&logoColor=white" alt="Python" />
  <img src="https://img.shields.io/badge/status-active-success?style=for-the-badge" alt="Status" />
</p>

<h1 align="center">⚔️ Albion Online Discord Bot V19 ⚔️</h1>

<p align="center">
  <strong>Bot Discord profissional multil\u00edngue para guildas de Albion Online</strong>
  <br>
  Sistema completo de regear, gest\u00e3o de balan\u00e7o, CTAs e muito mais!
</p>

---

## 📖 Sobre o Projeto

Bot Discord avan\u00e7ado desenvolvido especialmente para guildas de Albion Online, oferecendo:

- 🔍 **Consulta de Pre\u00e7os** - Busca em tempo real de pre\u00e7os do mercado do Albion Online
- 💰 **Sistema de Balan\u00e7o** - Gest\u00e3o completa de saldos de membros
- 🎯 **Gerenciamento de Regear** - Controle total de pedidos e pagamentos de regear
- 📅 **Sistema de CTA** - Cria\u00e7\u00e3o e fechamento automatizado de threads de CTA
- 🌐 **Suporte Multil\u00edngue** - 9 idiomas suportados com tradu\u00e7\u00f5es completas
- 🎭 **Sele\u00e7\u00e3o de Cargos** - Sistema interativo com bot\u00f5es Discord
- 💸 **Sistema de Multas** - Gest\u00e3o de multas com threads e notifica\u00e7\u00f5es

---

## ✨ Novidades da Vers\u00e3o 18

### 🔥 Melhorias Principais

#### 1. **Mensagens de Erro Simplificadas**
- ✅ `/build-price` e `/regear-pay` agora mostram apenas "Item n\u00e3o encontrado. Verifique se escreveu o nome correto"
- ❌ Removidas sugest\u00f5es autom\u00e1ticas que poluíam as mensagens

#### 2. **CTA Close Redesenhado**
- ✅ Dropdown unificado mostrando todos os CTAs abertos no formato: **CTA 02/10/2025 12:00**
- ✅ N\u00e3o precisa mais informar data e hora manualmente
- ✅ Mensagem de fechamento menciona automaticamente o cargo respons\u00e1vel
- ✅ Interface mais limpa e intuitiva

#### 3. **Estrutura Profissional**
- 📁 C\u00f3digo organizado em diret\u00f3rios (src/, bot/, docs/, bot-language/)
- 📚 Documenta\u00e7\u00e3o completa em m\u00faltiplos idiomas
- 🛠️ Configura\u00e7\u00e3o simplificada com pyproject.toml

---

## 🚀 Como Come\u00e7ar

### Pr\u00e9-requisitos

- Python 3.11 ou superior
- Conta Discord Developer com bot criado
- Token do bot Discord

### Instala\u00e7\u00e3o

1. **Clone o reposit\u00f3rio**
```bash
git clone https://github.com/jalinrabbeyalbion/v18.git
cd v18
```

2. **Instale as depend\u00eancias**
```bash
pip install discord-py aiohttp pillow
# ou usando uv (recomendado)
uv add discord-py aiohttp pillow
```

3. **Configure o token do bot**
```bash
# Crie um arquivo .env ou configure a vari\u00e1vel de ambiente
export DISCORD_BOT_TOKEN="seu_token_aqui"
```

4. **Execute o bot**
```bash
python src/main.py
```

### Primeira Execu\u00e7\u00e3o

Ap\u00f3s iniciar o bot pela primeira vez:

1. Use `/bot-install` para criar todos os cargos e canais automaticamente
2. O canal de sele\u00e7\u00e3o de cargos ser\u00e1 criado automaticamente (🎭select-your-role)
3. Configure o canal de logs com `/set-log-money #seu-canal-logs`

---

## 📁 Estrutura do Projeto

```
v18/
├── src/
│   └── main.py                 # C\u00f3digo principal do bot
├── bot-language/
│   └── translations.json       # Tradu\u00e7\u00f5es para 9 idiomas
├── docs/
│   ├── HOW_TO_USE.md          # Guia completo de comandos
│   ├── CONTRIBUTING.md        # Guia de contribui\u00e7\u00e3o
│   └── CHANGELOG.md           # Hist\u00f3rico de mudan\u00e7as
├── README.md                  # Este arquivo
├── pyproject.toml             # Depend\u00eancias do projeto
├── .gitignore                 # Arquivos ignorados pelo Git
├── assets/
│   └── fonts/        # NotoSans*.ttf fonts
├── tests/
│   └── test_import.py
├── examples/
├── archive/              # Fontes para suporte multil\u00edngue
└── multa_permissions.json     # Permiss\u00f5es de multa (gerado)
```

---

## 🎮 Comandos Dispon\u00edveis

### Para Todos os Membros 👥

- `/balance-check [member]` - Consulta saldo de um membro
- `/lb` - Mostra ranking completo de saldos
- `/build-price <items> [quality]` - Consulta pre\u00e7os de itens do Albion
- `/how-to-use` - Gera documenta\u00e7\u00e3o no idioma escolhido

### Para Membros com Cargos 🎭

- `/regear-post <role> <topic> [files]` - Envia pedido de regear (at\u00e9 5 arquivos)

### Para Admin/Manager O Rebanho 👑

- `/set-log-money <channel>` - Define canal de logs
- `/balance-add <member> <amount>` - Adiciona saldo
- `/balance-remove <member> <amount>` - Remove saldo
- `/regear-pay <member>` - Processa pagamento de regear
- `/cta-open <date> <time>` - Cria threads de CTA
- `/cta-close` - Fecha CTAs (dropdown unificado)
- `/multa-add <member> <amount> <reason>` - Aplica multa
- `/multa-remove <member> <amount>` - Remove multa
- `/multa-perms` - Gerencia permiss\u00f5es de multa
- `/setup-roles` - Configura canal de sele\u00e7\u00e3o de cargos

### Para Dono do Servidor 👑

- `/bot-language` - Altera idioma do bot
- `/bot-install` - Instala toda infraestrutura
- `/bot-delete` - Remove toda infraestrutura
- `/balance-reset` - Reseta todos os saldos

📚 **Documenta\u00e7\u00e3o completa:** Veja [HOW_TO_USE.md](docs/HOW_TO_USE.md) para guia detalhado em m\u00faltiplos idiomas

---

## 🌍 Idiomas Suportados

<table>
  <tr>
    <td>🇺🇸 English</td>
    <td>🇧🇷 Portugu\u00eas</td>
    <td>🇪🇸 Espa\u00f1ol</td>
  </tr>
  <tr>
    <td>🇩🇪 Deutsch</td>
    <td>🇫🇷 Fran\u00e7ais</td>
    <td>🇷🇺 Русский</td>
  </tr>
  <tr>
    <td>🇨🇳 中文</td>
    <td>🇯🇵 日本語</td>
    <td>🇰🇷 한국어</td>
  </tr>
</table>

---

## 🛠️ Tecnologias Utilizadas

- **Python 3.11** - Linguagem principal
- **discord.py 2.6.3** - Biblioteca Discord
- **aiohttp 3.12.15** - Cliente HTTP ass\u00edncrono
- **Pillow 11.3.0** - Processamento de imagens
- **Albion Online Data API** - Dados de mercado em tempo real

---

## 🤝 Contribuindo

Contribui\u00e7\u00f5es s\u00e3o sempre bem-vindas! Por favor, leia nosso [CONTRIBUTING.md](docs/CONTRIBUTING.md) para detalhes sobre o processo de contribui\u00e7\u00e3o.

### Como Contribuir

1. Fa\u00e7a um fork do projeto
2. Crie uma branch para sua feature (`git checkout -b feature/AmazingFeature`)
3. Commit suas mudan\u00e7as (`git commit -m 'Add some AmazingFeature'`)
4. Push para a branch (`git push origin feature/AmazingFeature`)
5. Abra um Pull Request

---

## 📝 Changelog

Todas as mudan\u00e7as importantes est\u00e3o documentadas no [CHANGELOG.md](docs/CHANGELOG.md).

### Vers\u00f5es Recentes

- **v18.0.0** (2025-10-03) - Mensagens simplificadas, CTA close redesenhado
- **v17.0.0** (2025-10-03) - Prote\u00e7\u00e3o de cargos, sistema de permiss\u00f5es
- **v16.0.0** (2025-10-03) - Corre\u00e7\u00f5es cr\u00edticas de bugs

---

## 📜 Licen\u00e7a

Este projeto \u00e9 distribu\u00eddo sob a licen\u00e7a MIT. Veja `LICENSE` para mais informa\u00e7\u00f5es.

---

## 💬 Suporte

Precisa de ajuda? Entre em contato:

- 📧 Abra uma [issue](https://github.com/jalinrabbeyalbion/v18/issues)
- 💬 Junte-se ao nosso servidor Discord
- 📖 Consulte a [documenta\u00e7\u00e3o completa](docs/HOW_TO_USE.md)

---

<p align="center">
  Feito com ❤️ para a comunidade de Albion Online
  <br>
  <sub>Bot desenvolvido e mantido pela guilda O Rebanho</sub>
</p>
