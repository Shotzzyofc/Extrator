import asyncio
import os
import datetime
import json
from telethon import TelegramClient, events

CONFIG_FILE = "config.json"


def carregar_config():
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            cfg = json.load(f)
        cfg.setdefault("filtro", "tudo")
        cfg.setdefault("alvo", "")
        cfg.setdefault("download_dir", "/sdcard/Download/previas_extraidas")
        return cfg

    print("Configure sua API do Telegram (api_id e api_hash em my.telegram.org).")
    api_id = int(input("API_ID: ").strip())
    api_hash = input("API_HASH: ").strip()
    return {
        "api_id": api_id,
        "api_hash": api_hash,
        "alvo": "",
        "download_dir": "/sdcard/Download/previas_extraidas",
        "filtro": "tudo",
    }


def salvar_config(cfg):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=4)


config = carregar_config()
os.makedirs(config["download_dir"], exist_ok=True)
client = TelegramClient("sessao_extrator", config["api_id"], config["api_hash"])


async def processar_mensagem(msg, sender_name="Desconhecido", chat_name="Chat"):
    if not msg:
        return

    tem_texto = bool(msg.text)
    tem_midia = bool(msg.video or msg.photo or msg.document)

    if config["filtro"] == "midia" and not tem_midia:
        return
    if config["filtro"] == "texto" and not tem_texto:
        return
    if not tem_texto and not tem_midia:
        return

    data_hora = msg.date.strftime("%d/%m/%Y %H:%M:%S") if msg.date else datetime.datetime.now().strftime("%d/%m/%Y %H:%M:%S")
    log_texto = (
        "\n========================================\n"
        f"DATA: {data_hora}\nCHAT: {chat_name}\nREMETENTE: {sender_name}\n"
        "----------------------------------------\n"
    )

    print("\n" + "=" * 45)
    print(f"[CHAT]: {chat_name} | [DE]: {sender_name}")

    if tem_texto:
        print(f"[TEXTO]:\n{msg.text}")
        log_texto += f"[TEXTO]:\n{msg.text}\n"

    if tem_midia:
        print("\n[MÍDIA] Tentando salvar arquivo disponível...")
        try:
            nome_base = f"{msg.id}"
            caminho = await msg.download_media(
                file=os.path.join(config["download_dir"], nome_base)
            )
            if caminho:
                nome_arquivo = os.path.basename(caminho)
                print(f"[SALVO] {caminho}")
                log_texto += f"\n[MÍDIA SALVA]: {nome_arquivo}\n"
            else:
                log_texto += "\n[MÍDIA]: Não foi possível baixar este arquivo.\n"
        except Exception as e:
            print(f"[AVISO] Mídia indisponível ou protegida: {e}")
            log_texto += f"\n[MÍDIA NÃO SALVA]: {e}\n"

    log_path = os.path.join(config["download_dir"], "historico_extraido.txt")
    try:
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(log_texto)
    except OSError as e:
        print(f"[ERRO] Não foi possível gravar o histórico: {e}")


@client.on(events.NewMessage)
async def handler(event):
    alvo = str(config.get("alvo", "")).strip().replace("@", "").lower()
    if not alvo:
        return

    chat = await event.get_chat()
    username = (getattr(chat, "username", "") or "").lower()

    if username == alvo or str(event.chat_id) == alvo:
        sender = await event.get_sender()
        sender_name = (
            getattr(sender, "first_name", None)
            or getattr(sender, "title", None)
            or getattr(sender, "username", None)
            or "Desconhecido"
        )
        chat_name = (
            getattr(chat, "title", None)
            or getattr(chat, "first_name", None)
            or getattr(chat, "username", None)
            or str(event.chat_id)
        )
        await processar_mensagem(event.message, sender_name, chat_name)


def mostrar_banner():
    verde = "\033[0;32m"
    reset = "\033[0m"
    print(f"{verde}┌──────────────────────────────────────────────────────────────────┐{reset}")
    print(f"{verde}                 EXTRATOR TELEGRAM :: SYSTEM PRO{reset}")
    print(f"{verde}└──────────────────────────────────────────────────────────────────┘{reset}")


async def obter_entidade_alvo(alvo):
    alvo = str(alvo).strip()
    if alvo.startswith("-") or alvo.isdigit():
        target_id = int(alvo)
        async for dialog in client.iter_dialogs():
            if dialog.id == target_id:
                return dialog.entity
        raise ValueError("ID não encontrado nas conversas da sua conta.")
    return await client.get_entity(alvo)


async def extrair_historico(entidade, limite):
    chat_name = (
        getattr(entidade, "title", None)
        or getattr(entidade, "first_name", None)
        or getattr(entidade, "username", None)
        or str(getattr(entidade, "id", "Chat"))
    )
    print(f"\n[INFO] Lendo histórico de: {chat_name}")
    print("[INFO] 0 = todo o histórico disponível; um número = quantidade máxima.")

    total = 0
    async for msg in client.iter_messages(entidade, limit=limite):
        sender = await msg.get_sender()
        sender_name = (
            getattr(sender, "first_name", None)
            or getattr(sender, "title", None)
            or getattr(sender, "username", None)
            or "Desconhecido"
        )
        await processar_mensagem(msg, sender_name, chat_name)
        total += 1

    print(f"\n[OK] Leitura concluída. Mensagens verificadas: {total}")


async def listar_contatos():
    contatos = []
    async for dialog in client.iter_dialogs():
        if dialog.is_user and not getattr(dialog.entity, "bot", False):
            contatos.append(dialog)

    if not contatos:
        print("\nNenhuma conversa privada com usuário foi encontrada.")
        return []

    print("\n--- CONVERSAS PRIVADAS ---")
    for i, dialog in enumerate(contatos, 1):
        username = getattr(dialog.entity, "username", None)
        identificador = f"@{username}" if username else f"ID {dialog.id}"
        print(f"[{i}] {dialog.name} — {identificador}")

    print(f"\nTotal: {len(contatos)} conversas.")
    return contatos


async def painel():
    while True:
        os.system("clear")
        mostrar_banner()

        print("\n[1] Trocar alvo (grupo, canal ou usuário)")
        print("[2] Alterar pasta de salvamento")
        print("[3] Alterar API_ID/API_HASH")
        print(f"[4] Filtro de extração: [{config['filtro'].upper()}]")
        print("[5] Extrair histórico do alvo atual")
        print("[6] Extrair de todos os grupos/canais (20 mensagens por chat)")
        print("[7] Listar IDs dos grupos/canais")
        print("[8] Sair")
        print("[9] Escolher contato privado e extrair histórico")
        print("[10] Listar conversas privadas")

        opcao = (await asyncio.to_thread(input, "\nEscolha: ")).strip()

        if opcao == "1":
            novo_alvo = (await asyncio.to_thread(input, "Username ou ID: ")).strip()
            if novo_alvo:
                config["alvo"] = novo_alvo
                salvar_config(config)
                print("[OK] Alvo atualizado.")
                await asyncio.sleep(1)

        elif opcao == "2":
            novo_dir = (await asyncio.to_thread(input, "Novo caminho: ")).strip()
            if novo_dir:
                os.makedirs(novo_dir, exist_ok=True)
                config["download_dir"] = novo_dir
                salvar_config(config)
                print("[OK] Pasta atualizada.")
                await asyncio.sleep(1)

        elif opcao == "3":
            try:
                novo_id = int(await asyncio.to_thread(input, "API_ID: "))
                novo_hash = (await asyncio.to_thread(input, "API_HASH: ")).strip()
                if novo_hash:
                    config["api_id"] = novo_id
                    config["api_hash"] = novo_hash
                    salvar_config(config)
                    print("[OK] API salva. Reinicie o programa para aplicar.")
                    await asyncio.sleep(2)
                    return
            except ValueError:
                print("[ERRO] API_ID deve ser numérico.")
                await asyncio.sleep(2)

        elif opcao == "4":
            print("\n[1] Tudo  [2] Apenas mídias  [3] Apenas textos")
            filtro = (await asyncio.to_thread(input, "Filtro: ")).strip()
            config["filtro"] = {"1": "tudo", "2": "midia", "3": "texto"}.get(filtro, config["filtro"])
            salvar_config(config)

        elif opcao == "5":
            try:
                if not config.get("alvo"):
                    print("[AVISO] Configure um alvo primeiro na opção 1.")
                    await asyncio.sleep(2)
                    continue
                entidade = await obter_entidade_alvo(config["alvo"])
                limite_txt = (await asyncio.to_thread(input, "Quantidade (200 padrão; 0 = tudo): ")).strip()
                limite = int(limite_txt or "200")
                await extrair_historico(entidade, None if limite == 0 else limite)
                print("\nEscutando novas mensagens desse alvo. Ctrl+C para voltar.")
                while True:
                    await asyncio.sleep(1)
            except KeyboardInterrupt:
                print("\n[INFO] Captura interrompida.")
                await asyncio.sleep(1)
            except Exception as e:
                print(f"[ERRO] {e}")
                await asyncio.sleep(3)

        elif opcao == "6":
            try:
                print("\n[INFO] Lendo grupos e canais (20 mensagens por chat).")
                async for dialog in client.iter_dialogs():
                    if dialog.is_group or dialog.is_channel:
                        print(f"\n>>> {dialog.name}")
                        await extrair_historico(dialog.entity, 20)
                        await asyncio.sleep(1)
                print("\n[OK] Varredura concluída.")
                await asyncio.to_thread(input, "Enter para voltar...")
            except KeyboardInterrupt:
                print("\n[INFO] Varredura interrompida.")
                await asyncio.sleep(1)

        elif opcao == "7":
            async for dialog in client.iter_dialogs():
                if dialog.is_group or dialog.is_channel:
                    username = getattr(dialog.entity, "username", None)
                    print(f"\nNome: {dialog.name}\nID: {dialog.id}\nUser: @{username}" if username else f"\nNome: {dialog.name}\nID: {dialog.id}\nUser: Privado/Sem @")
            await asyncio.to_thread(input, "\nEnter para voltar...")

        elif opcao == "8":
            await client.disconnect()
            return

        elif opcao == "9":
            try:
                contatos = await listar_contatos()
                if not contatos:
                    await asyncio.to_thread(input, "\nEnter para voltar...")
                    continue

                escolha = (await asyncio.to_thread(input, "\nNúmero do contato: ")).strip()
                indice = int(escolha) - 1
                if indice < 0 or indice >= len(contatos):
                    print("[ERRO] Número inválido.")
                    await asyncio.sleep(2)
                    continue

                dialog = contatos[indice]
                limite_txt = (await asyncio.to_thread(
                    input, "Mensagens (200 padrão; 0 = todo o histórico disponível): "
                )).strip()
                limite = int(limite_txt or "200")
                if limite < 0:
                    print("[ERRO] Informe 0 ou um número positivo.")
                    await asyncio.sleep(2)
                    continue

                config["alvo"] = str(dialog.id)
                salvar_config(config)
                await extrair_historico(dialog.entity, None if limite == 0 else limite)
                print("\n[INFO] Monitorando novas mensagens deste contato. Ctrl+C para voltar.")
                while True:
                    await asyncio.sleep(1)

            except KeyboardInterrupt:
                print("\n[INFO] Captura interrompida.")
                await asyncio.sleep(1)
            except (ValueError, IndexError):
                print("[ERRO] Seleção ou quantidade inválida.")
                await asyncio.sleep(2)
            except Exception as e:
                print(f"[ERRO] {e}")
                await asyncio.sleep(3)

        elif opcao == "10":
            await listar_contatos()
            await asyncio.to_thread(input, "\nEnter para voltar...")


async def main():
    print("Autenticando no Telegram...")
    try:
        await client.start()
        print("[OK] Conectado.")
        await painel()
    except Exception as e:
        print(f"[ERRO] Falha ao conectar: {e}")
    finally:
        if client.is_connected():
            await client.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
    
