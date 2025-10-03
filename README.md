<p align="center">
  <img src="https://img.shields.io/github/license/jalinrabbeyalbion/v18?style=for-the-badge" alt="License" />
  <img src="https://img.shields.io/badge/version-19.0.0-blue?style=for-the-badge" alt="Version" />
  <img src="https://img.shields.io/badge/discord.py-2.6.3-7289da?style=for-the-badge&logo=discord&logoColor=white" alt="Discord.py" />
  <img src="https://img.shields.io/badge/python-3.11-3776ab?style=for-the-badge&logo=python&logoColor=white" alt="Python" />
  <img src="https://img.shields.io/badge/status-active-success?style=for-the-badge" alt="Status" />
</p>

<h1 align="center">⚔️ Albion Online Discord Bot V19 ⚔️</h1>

<p align="center">
  <strong>Bot Discord profissional multilíngue para guildas de Albion Online</strong>
  <br>
  Sistema completo de regear, gestão de balanço, CTAs e muito mais!
</p>

---

## 📖 Sobre o Projeto

Bot Discord avançado desenvolvido especialmente para guildas de Albion Online, oferecendo:

- 🔍 **Consulta de Preços** - Busca em tempo real de preços do mercado do Albion Online
- 💰 **Sistema de Balanço** - Gestão completa de saldos de membros
- 🎯 **Gerenciamento de Regear** - Controle total de pedidos e pagamentos de regear
- 📅 **Sistema de CTA** - Criação e fechamento automatizado de threads de CTA
- 🌐 **Suporte Multilíngue** - 9 idiomas suportados com traduções completas
- 🎭 **Seleção de Cargos** - Sistema interativo com botões Discord
- 💸 **Sistema de Multas** - Gestão de multas com threads e notificações

---

## ✨ Novidades da Versão 18

### 🔥 Melhorias Principais

#### 1. **Mensagens de Erro Simplificadas**
- ✅ `/build-price` e `/regear-pay` agora mostram apenas "Item não encontrado. Verifique se escreveu o nome correto"
- ❌ Removidas sugestões automáticas que poluíam as mensagens

#### 2. **CTA Close Redesenhado**
- ✅ Dropdown unificado mostrando todos os CTAs abertos no formato: **CTA 02/10/2025 12:00**
- ✅ Não precisa mais informar data e hora manualmente
- ✅ Mensagem de fechamento menciona automaticamente o cargo responsável
- ✅ Interface mais limpa e intuitiva

#### 3. **Estrutura Profissional**
- 📁 Código organizado em diretórios (src/, bot/, docs/, bot-language/)
- 📚 Documentação completa em múltiplos idiomas
- 🛠️ Configuração simplificada com pyproject.toml

---

## 🚀 Como Começar

### Pré-requisitos

- Python 3.11 ou superior
- Conta Discord Developer com bot criado
- Token do bot Discord

### Instalação

1. **Clone o repositório**
```bash
git clone https://github.com/jalinrabbeyalbion/v18.git
cd v18
```

2. **Instale as dependências**
```bash
pip install discord-py aiohttp pillow
# ou usando uv (recomendado)
uv add discord-py aiohttp pillow
```

3. **Configure o token do bot**
```bash
# Crie um arquivo .env ou configure a variável de ambiente
export DISCORD_BOT_TOKEN="seu_token_aqui"
```

4. **Execute o bot**
```bash
python src/main.py
```

### Primeira Execução

Após iniciar o bot pela primeira vez:

1. Use `/bot-install` para criar todos os cargos e canais automaticamente
2. O canal de seleção de cargos será criado automaticamente (🎭select-your-role)
3. Configure o canal de logs com `/set-log-money #seu-canal-logs`

---

## 📁 Estrutura do Projeto

```
AlbionBot-V19/
├── src/
│   └── main.py                 # Código principal do bot
├── bot-language/
│   └── translations.json       # Traduções para 9 idiomas
├── docs/
│   ├── HOW_TO_USE.md          # Guia completo de comandos
│   ├── CONTRIBUTING.md        # Guia de contribuição
│   └── CHANGELOG.md           # Histórico de mudanças
├── assets/
│   └── fonts/                 # Fontes NotoSans para suporte multilíngue
│       ├── NotoSansArabic-VariableFont_wdth,wght.ttf
│       ├── NotoSans-Italic-VariableFont_wdth,wght.ttf
│       ├── NotoSansJP-VariableFont_wght.ttf
│       ├── NotoSansKR-VariableFont_wght.ttf
│       ├── NotoSansSC-VariableFont_wght.ttf
│       └── NotoSansTC-VariableFont_wght.ttf
├── tests/
│   └── test_import.py         # Testes de importação
├── examples/                  # Exemplos de uso (futuro)
├── archive/                   # Arquivos históricos
│   ├── .local_backup/
│   └── README.md
├── .env.example               # Template para configuração
├── .gitignore                 # Arquivos ignorados pelo Git
├── README.md                  # Este arquivo
├── pyproject.toml             # Dependências do projeto
└── multa_permissions.json     # Permissões de multa (gerado em runtime)
```

---

## 🎮 Comandos Disponíveis

### Para Todos os Membros 👥

- `/balance-check [member]` - Consulta saldo de um membro
- `/lb` - Mostra ranking completo de saldos
- `/build-price <items> [quality]` - Consulta preços de itens do Albion
- `/how-to-use` - Gera documentação no idioma escolhido

### Para Membros com Cargos 🎭

- `/regear-post <role> <topic> [files]` - Envia pedido de regear (até 5 arquivos)

### Para Admin/Manager O Rebanho 👑

- `/set-log-money <channel>` - Define canal de logs
- `/balance-add <member> <amount>` - Adiciona saldo
- `/balance-remove <member> <amount>` - Remove saldo
- `/regear-pay <member>` - Processa pagamento de regear
- `/cta-open <date> <time>` - Cria threads de CTA
- `/cta-close` - Fecha CTAs (dropdown unificado)
- `/multa-add <member> <amount> <reason>` - Aplica multa
- `/multa-remove <member> <amount>` - Remove multa
- `/multa-perms` - Gerencia permissões de multa
- `/setup-roles` - Configura canal de seleção de cargos

### Para Dono do Servidor 👑

- `/bot-language` - Altera idioma do bot
- `/bot-install` - Instala toda infraestrutura
- `/bot-delete` - Remove toda infraestrutura
- `/balance-reset` - Reseta todos os saldos

📚 **Documentação completa:** Veja [HOW_TO_USE.md](docs/HOW_TO_USE.md) para guia detalhado em múltiplos idiomas

---

## 🌍 Idiomas Suportados

<table>
  <tr>
    <td>🇺🇸 English</td>
    <td>🇧🇷 Português</td>
    <td>🇪🇸 Español</td>
  </tr>
  <tr>
    <td>🇩🇪 Deutsch</td>
    <td>🇫🇷 Français</td>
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
- **aiohttp 3.12.15** - Cliente HTTP assíncrono
- **Pillow 11.3.0** - Processamento de imagens
- **Albion Online Data API** - Dados de mercado em tempo real

---

## 🤝 Contribuindo

Contribuições são sempre bem-vindas! Por favor, leia nosso [CONTRIBUTING.md](docs/CONTRIBUTING.md) para detalhes sobre o processo de contribuição.

### Como Contribuir

1. Faça um fork do projeto
2. Crie uma branch para sua feature (`git checkout -b feature/AmazingFeature`)
3. Commit suas mudanças (`git commit -m 'Add some AmazingFeature'`)
4. Push para a branch (`git push origin feature/AmazingFeature`)
5. Abra um Pull Request

---

## 📝 Changelog

Todas as mudanças importantes estão documentadas no [CHANGELOG.md](docs/CHANGELOG.md).

### Versões Recentes

- **v19.0.0** (2025-10-03) - Reorganização profissional, segurança aprimorada, testes implementados
- **v18.0.0** (2025-10-03) - Mensagens simplificadas, CTA close redesenhado
- **v17.0.0** (2025-10-03) - Proteção de cargos, sistema de permissões

---

## 📜 Licença

Este projeto é distribuído sob a licença MIT. Veja `LICENSE` para mais informações.

---

## 💬 Suporte

Precisa de ajuda? Entre em contato:

- 📧 Abra uma [issue](https://github.com/jalinrabbeyalbion/v18/issues)
- 💬 Junte-se ao nosso servidor Discord
- 📖 Consulte a [documentação completa](docs/HOW_TO_USE.md)

---

<p align="center">
  Feito com ❤️ para a comunidade de Albion Online
  <br>
  <sub>Bot desenvolvido e mantido pela guilda O Rebanho</sub>
</p>
