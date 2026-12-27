# Vital

Aplicação de saúde pessoal para uma pulseira **Fitbit** ligada à app **Google Health**: sono, recuperação, pulso, treinos,
comida por fotografia, avisos e uma equipa de assistentes. Corre no seu servidor e os dados ficam lá.

Instala-se no Android pelo Chrome e no computador pelo Chrome ou Edge. Não é um ficheiro APK.

Não é um dispositivo médico, não faz diagnósticos e não substitui um médico. Em emergência: 112.

## O que precisa

| O quê | Para quê | Obrigatório |
|---|---|---|
| Servidor com Ubuntu ou Debian, sempre ligado | correr a aplicação | sim |
| Conta [Tailscale](https://tailscale.com) (grátis) | abrir a app de fora de casa, só para si | sim |
| Conta Google da pulseira | ler os dados | sim |
| Subscrição do Claude | equipa de assistentes e análise das fotografias de comida | não |

Sem Claude funcionam os dados, os gráficos, a recuperação, os avisos e o plano geral de doença.

## 1. Pôr no servidor

No computador, na página do repositório: **Code**, **Download ZIP**. Depois, no PowerShell (mude `utilizador` e `servidor`):

```
scp "$HOME\Downloads\vital-app-main.zip" utilizador@servidor:
ssh utilizador@servidor
```

Já dentro do servidor:

```
sudo apt update && sudo apt install -y unzip
unzip vital-app-main.zip && mv vital-app-main vital
```

## 2. Tailscale

No servidor:

```
curl -fsSL https://tailscale.com/install.sh | sh
sudo tailscale up
```

Instale também o Tailscale no telemóvel e no computador, **com a mesma conta**.

## 3. Claude (só se quiser a equipa)

```
curl -fsSL https://claude.ai/install.sh | bash
~/.local/bin/claude setup-token
```

O segundo comando mostra um código de acesso. Vai pô-lo no passo 4. É um segredo: não o partilhe.

## 4. Instalar

```
bash ~/vital/instalar.sh
```

Se fez o passo 3, junte o código ao ficheiro de definições e reinicie:

```
nano ~/vital/.env
```

Acrescente uma linha `CLAUDE_CODE_OAUTH_TOKEN=` seguida do código. Grave (Ctrl+O, Enter, Ctrl+X) e depois:

```
sudo systemctl restart vital
```

## 5. No telemóvel Android

1. Ligue o Tailscale.
2. Abra no Chrome o endereço que o instalador mostrou.
3. Toque em **Instalar o Vital** (Mais, Definições, Aplicação) ou nos três pontos, **Instalar aplicação**.
4. Abra pelo ícone e toque em **Ativar notificações**.

No computador é igual: abra o endereço no Chrome ou Edge e instale.

## 6. Ligar a pulseira

Na app, toque em **Ligar a pulseira** e siga os passos (é mais fácil no computador). Cria o seu próprio projeto na
Google Cloud; o ID e o segredo são só seus. Antes, confirme no telemóvel que a pulseira sincroniza com a app Google Health.

## Atualizar

Descarregue o ZIP novo, copie por cima da pasta e corra outra vez `bash ~/vital/instalar.sh`. A pasta `dados` e o `.env`
não vêm no ZIP, por isso não se perdem.

```
unzip -o vital-app-main.zip && cp -r vital-app-main/. vital/ && bash vital/instalar.sh
```

## Segurança

- A app só ouve dentro do próprio servidor. Quem a mostra é o Tailscale, e só entra a conta indicada em `VITAL_DONO`.
- **Nunca** use `tailscale funnel`: isso punha a app na internet.
- Cópia dos dados: Mais, Definições, Aplicação, **Descarregar cópia**. Guarde-a em sítio privado.
