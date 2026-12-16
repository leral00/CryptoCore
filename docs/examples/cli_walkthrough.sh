#!/usr/bin/env bash
# Сквозной сценарий CLI. Требуется команда `cryptocore` (pip install -e .).
set -euo pipefail

WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
cd "$WORK"

KEY=3a9f1c7e5b2d8046a1c3e9f07b5d2c84     # демонстрационный ключ, не для реальных данных
echo "секретное сообщение" > secret.txt

echo "== шифрование во всех режимах =="
for mode in ecb cbc cfb ofb ctr gcm etm; do
  cryptocore --algorithm aes --mode "$mode" --encrypt --key "$KEY" --input secret.txt --output "secret.$mode" 2>/dev/null
  cryptocore --algorithm aes --mode "$mode" --decrypt --key "$KEY" --input "secret.$mode" --output "check.$mode" 2>/dev/null
  cmp secret.txt "check.$mode" && echo "$mode: OK"
done

echo "== GCM с AAD =="
AAD=$(printf 'database_version_3.2' | od -An -tx1 | tr -d ' \n')
cryptocore --algorithm aes --mode gcm --encrypt --key "$KEY" --input secret.txt --output db.enc --aad "$AAD" 2>/dev/null
cryptocore --algorithm aes --mode gcm --decrypt --key "$KEY" --input db.enc --output db.out --aad "$AAD" 2>/dev/null
if cryptocore --algorithm aes --mode gcm --decrypt --key "$KEY" --input db.enc --output bad.out --aad 00 2>/dev/null; then
  echo "ОШИБКА: неверный AAD принят"; exit 1
else
  echo "неверный AAD отклонён, выходной файл не создан: $([ -e bad.out ] && echo НЕТ || echo да)"
fi

echo "== хеш и HMAC =="
cryptocore dgst --algorithm sha256 --input secret.txt
cryptocore dgst --algorithm sha256 --hmac --key 000102030405060708090a0b0c0d0e0f --input secret.txt --output secret.hmac
cryptocore dgst --algorithm sha256 --hmac --key 000102030405060708090a0b0c0d0e0f --input secret.txt --verify secret.hmac

echo "== пароль -> ключ =="
cryptocore derive --password "demo password" --salt 00112233445566778899aabbccddeeff --iterations 1000 --length 16 2>/dev/null
