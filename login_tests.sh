#!/usr/bin/env bash

BASE_URL="http://localhost:5000"

echo "== Login tests =="

# 1) Correct login
echo
echo "[1] Correct login (should be 200)"
curl -s -o /dev/null -w "Status: %{http_code}\n" \
  -X POST "$BASE_URL/login" \
  -H "Content-Type: application/json" \
  -d '{
    "username": "curl_test_user",
    "password": "curl-test-pass-123"
  }'

# 2) Wrong password
echo
echo "[2] Wrong password (should be 401)"
curl -s -o /dev/null -w "Status: %{http_code}\n" \
  -X POST "$BASE_URL/login" \
  -H "Content-Type: application/json" \
  -d '{
    "username": "curl_test_user",
    "password": "totally-wrong"
  }'

# 3) Unknown user
echo
echo "[3] Unknown username (should be 401)"
curl -s -o /dev/null -w "Status: %{http_code}\n" \
  -X POST "$BASE_URL/login" \
  -H "Content-Type: application/json" \
  -d '{
    "username": "not_a_real_user_123",
    "password": "anything"
  }'

# 4) Missing password
echo
echo "[4] Missing password (should be 400)"
curl -s -o /dev/null -w "Status: %{http_code}\n" \
  -X POST "$BASE_URL/login" \
  -H "Content-Type: application/json" \
  -d '{
    "username": "curl_test_user"
  }'
