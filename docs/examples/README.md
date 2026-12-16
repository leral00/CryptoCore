# Примеры

Запускайте из корня репозитория (скрипты сами добавляют `src` в путь поиска).

| Файл | Что показывает |
|---|---|
| `library_usage.py` | использование библиотеки: AES-блок, режимы, GCM с AAD, хеши, HMAC/CMAC, PBKDF2, иерархия ключей, ETM |
| `cli_walkthrough.sh` | сквозной сценарий CLI: шифрование всех режимов, GCM с AAD, хеш, HMAC, пароль → ключ |

```bash
python docs/examples/library_usage.py
bash docs/examples/cli_walkthrough.sh      # нужна установленная команда cryptocore (pip install -e .)
```

Ключи в примерах — демонстрационные. Не используйте их для реальных данных.
