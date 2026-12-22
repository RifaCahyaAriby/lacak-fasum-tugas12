#!/usr/bin/env bash
# ==============================================================================
# Lacak Fasum - Simple EC2 Linux System & Service Monitor (Tugas 11 - Soal 3)
# Kelompok Rahul | IF-12-05 | CAK3EAB3 Komputasi Awan dan Terdistribusi
# ==============================================================================

set -euo pipefail

LOG_FILE="/tmp/lacak_fasum_health.log"
APP_URL="${1:-http://127.0.0.1:5000/api/health}"
TIMESTAMP="$(date '+%Y-%m-%d %H:%M:%S')"

echo "=========================================="
echo " LACAK FASUM - EC2 LINUX SYSTEM MONITOR"
echo " Waktu    : ${TIMESTAMP}"
echo " Hostname : $(hostname)"
echo " OS       : $(grep -E '^PRETTY_NAME=' /etc/os-release 2>/dev/null | cut -d= -f2 | tr -d '"' || uname -s)"
echo " Kernel   : $(uname -r)"
echo " Uptime   : $(uptime -p 2>/dev/null || uptime)"
echo "=========================================="

echo ""
echo "[1] Kapasitas Penyimpanan (Root Partition /):"
df -h / | awk 'NR==1 || NR==2 {printf "    %-18s %-8s %-8s %-8s %-6s %s\n", $1, $2, $3, $4, $5, $6}'

echo ""
echo "[2] Penggunaan Memori (RAM):"
free -h | awk 'NR==1 || NR==2 {printf "    %-10s %-10s %-10s %-10s\n", $1, $2, $3, $4}'

echo ""
echo "[3] Beban CPU (Load Average):"
awk '{printf "    1m: %s | 5m: %s | 15m: %s\n", $1, $2, $3}' /proc/loadavg

echo ""
echo "[4] Pengecekan Endpoint HTTP Lacak Fasum (${APP_URL}):"
if command -v curl >/dev/null 2>&1; then
  HTTP_CODE="$(curl -s -o /dev/null -w '%{http_code}' --max-time 3 "${APP_URL}" || echo "000")"
  if [[ "${HTTP_CODE}" == "200" ]]; then
    STATUS="UP (HTTP 200 OK)"
  else
    STATUS="DOWN / BELUM BERJALAN (HTTP ${HTTP_CODE})"
  fi
else
  STATUS="curl tidak tersedia"
fi
echo "    Status API : ${STATUS}"

echo "${TIMESTAMP} | host=$(hostname) | api_status=${STATUS}" >> "${LOG_FILE}"
echo ""
echo "[OK] Ringkasan pemantauan dicatat ke ${LOG_FILE}"
