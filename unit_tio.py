#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
╔══════════════════════════════════════════════════════════════════╗
║           🔥 BUMS AUTO CLAIM BOT - MULTI WALLET 🔥               ║
║                                                                  ║
║  Contract: 0x0cbc01c5d4554b16bdae8ee81119d0ac065c5791          ║
║  Network: Ethereum Mainnet                                       ║
║  Pool: 512 BUM NFT (tokenId 1537-2048)                           ║
║  Limit: 1 claim per wallet                                       ║
╚══════════════════════════════════════════════════════════════════╝

📱 CARA INSTALL DI TERMUX (Lihat bagian bawah file ini)

⚠️  PERINGATAN:
   - Private key adalah ASSET ANDA. Jangan pernah share ke siapapun!
   - Simpan file ini di tempat aman (jangan di cloud/public)
   - Setiap wallet butuh ~0.001-0.002 ETH untuk gas fee
"""

import json
import time
import sys
import os
from datetime import datetime
from web3 import Web3
from eth_account import Account

# ═══════════════════════════════════════════════════════════════════
#                        KONFIGURASI ANDA
# ═══════════════════════════════════════════════════════════════════

# 📝 ISI PRIVATE KEY WALLET ANDA DI SINI
# Format: "0x..." atau tanpa "0x" juga bisa
# Setiap wallet bisa claim MAKSIMAL 1 BUM
PRIVATE_KEYS = [
    # Contoh (GANTI DENGAN PRIVATE KEY ANDA):
    # "0x1234567890abcdef1234567890abcdef1234567890abcdef1234567890abcdef",
    # "0xfedcba0987654321fedcba0987654321fedcba0987654321fedcba0987654321",
]

# 🌐 RPC CONFIG (Bisa pakai default atau ganti dengan Infura/Alchemy)
# Default = Public RPC (gratis, auto-switch jika down)
# Premium = Infura/Alchemy (lebih stabil, perlu API key)
RPC_URLS = [
    "https://eth.llamarpc.com",
    "https://rpc.ankr.com/eth",
    "https://ethereum-rpc.publicnode.com",
    "https://eth.drpc.org",
]

# ⛽ GAS CONFIG
GAS_LIMIT = 300000
MAX_GAS_GWEI = 50              # Turunkan ke 20-30 jika gas mahal
PRIORITY_FEE_GWEI = 1.5        # Tip untuk miner/validator

# ⏱️  BOT CONFIG
CHECK_INTERVAL = 15            # Cek status setiap 15 detik
RETRY_DELAY = 10               # Delay retry jika gagal (detik)
MAX_RETRIES = 3                # Max retry per wallet

# ═══════════════════════════════════════════════════════════════════
#                     CONTRACT CONFIG (JANGAN UBAH)
# ═══════════════════════════════════════════════════════════════════

BUMS_CONTRACT = "0x0cbc01c5d4554b16bdae8ee81119d0ac065c5791"

BUMS_ABI = [
    {"inputs": [], "name": "claim", "outputs": [], "stateMutability": "nonpayable", "type": "function"},
    {"inputs": [], "name": "claimPoolLength", "outputs": [{"internalType": "uint256", "name": "", "type": "uint256"}], "stateMutability": "view", "type": "function"},
    {"inputs": [], "name": "nextClaimBlock", "outputs": [{"internalType": "uint256", "name": "", "type": "uint256"}], "stateMutability": "view", "type": "function"},
    {"inputs": [], "name": "cooldownEnded", "outputs": [{"internalType": "bool", "name": "", "type": "bool"}], "stateMutability": "view", "type": "function"},
    {"inputs": [], "name": "deployerOnly", "outputs": [{"internalType": "bool", "name": "", "type": "bool"}], "stateMutability": "view", "type": "function"},
    {"inputs": [{"internalType": "address", "name": "", "type": "address"}], "name": "hasClaimed", "outputs": [{"internalType": "bool", "name": "", "type": "bool"}], "stateMutability": "view", "type": "function"},
    {"inputs": [], "name": "initialized", "outputs": [{"internalType": "bool", "name": "", "type": "bool"}], "stateMutability": "view", "type": "function"},
    {"inputs": [{"internalType": "address", "name": "_user", "type": "address"}], "name": "balanceOf", "outputs": [{"internalType": "uint256", "name": "balance", "type": "uint256"}], "stateMutability": "view", "type": "function"},
    {"anonymous": False, "inputs": [{"indexed": True, "internalType": "address", "name": "claimer", "type": "address"}, {"indexed": True, "internalType": "uint256", "name": "tokenId", "type": "uint256"}], "name": "Claimed", "type": "event"},
]

# ═══════════════════════════════════════════════════════════════════
#                        CLASS BOT
# ═══════════════════════════════════════════════════════════════════

class Colors:
    BLUE = "\033[94m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    RED = "\033[91m"
    CYAN = "\033[96m"
    MAGENTA = "\033[95m"
    BOLD = "\033[1m"
    RESET = "\033[0m"

class BumsClaimBot:
    def __init__(self):
        self.w3 = None
        self.contract = None
        self.wallets = []
        self.current_rpc_index = 0
        self.stats = {"attempted": 0, "success": 0, "failed": 0}

    def banner(self):
        print(f"""
{Colors.CYAN}{Colors.BOLD}
╔══════════════════════════════════════════════════════════════════╗
║           🔥 BUMS AUTO CLAIM BOT - MULTI WALLET 🔥               ║
║                                                                  ║
║  Contract: {BUMS_CONTRACT[:20]}...{BUMS_CONTRACT[-8:]}          ║
║  Network: Ethereum Mainnet  |  Chain ID: 1                       ║
╚══════════════════════════════════════════════════════════════════╝
{Colors.RESET}""")

    def log(self, msg, level="INFO"):
        timestamp = datetime.now().strftime("%H:%M:%S")
        colors = {
            "INFO": Colors.BLUE,
            "SUCCESS": Colors.GREEN,
            "WARNING": Colors.YELLOW,
            "ERROR": Colors.RED,
            "CLAIM": Colors.MAGENTA,
            "WAIT": Colors.CYAN,
        }
        color = colors.get(level, Colors.BLUE)
        prefix = {
            "INFO": "ℹ️ ",
            "SUCCESS": "✅ ",
            "WARNING": "⚠️  ",
            "ERROR": "❌ ",
            "CLAIM": "🎲 ",
            "WAIT": "⏳ ",
        }.get(level, "")
        print(f"{color}[{timestamp}] {prefix}{msg}{Colors.RESET}")

    def connect_rpc(self):
        for i, url in enumerate(RPC_URLS):
            try:
                self.log(f"Connecting to RPC {i+1}/{len(RPC_URLS)}...")
                w3 = Web3(Web3.HTTPProvider(url, request_kwargs={'timeout': 30}))
                if w3.is_connected():
                    self.w3 = w3
                    self.contract = self.w3.eth.contract(
                        address=Web3.to_checksum_address(BUMS_CONTRACT),
                        abi=BUMS_ABI
                    )
                    self.current_rpc_index = i
                    chain_id = w3.eth.chain_id
                    block = w3.eth.block_number
                    self.log(f"Connected! Chain: {chain_id} | Block: {block:,}", "SUCCESS")
                    return True
            except Exception as e:
                continue
        self.log("All RPC connections failed! Check internet.", "ERROR")
        return False

    def load_wallets(self):
        if not PRIVATE_KEYS:
            self.log("PRIVATE_KEYS kosong! Edit file ini dulu.", "ERROR")
            return False

        valid_count = 0
        for i, pk in enumerate(PRIVATE_KEYS):
            try:
                pk = pk.strip()
                if not pk:
                    continue
                if not pk.startswith("0x"):
                    pk = "0x" + pk
                account = Account.from_key(pk)
                self.wallets.append({
                    "index": i + 1,
                    "address": account.address,
                    "private_key": pk,
                    "claimed": False,
                    "has_claimed": False,
                    "eth_balance": 0,
                    "tx_hash": None,
                    "error": None,
                })
                valid_count += 1
            except Exception as e:
                self.log(f"Private key #{i+1} INVALID: {str(e)[:40]}", "ERROR")

        if valid_count == 0:
            self.log("Tidak ada wallet valid!", "ERROR")
            return False

        self.log(f"Loaded {valid_count} wallet(s)", "SUCCESS")
        return True

    def get_contract_status(self):
        try:
            return {
                "initialized": self.contract.functions.initialized().call(),
                "pool_length": self.contract.functions.claimPoolLength().call(),
                "next_block": self.contract.functions.nextClaimBlock().call(),
                "cooldown_ended": self.contract.functions.cooldownEnded().call(),
                "deployer_only": self.contract.functions.deployerOnly().call(),
                "current_block": self.w3.eth.block_number,
            }
        except:
            return None

    def check_wallet(self, wallet):
        try:
            wallet["has_claimed"] = self.contract.functions.hasClaimed(wallet["address"]).call()
            balance = self.w3.eth.get_balance(wallet["address"])
            wallet["eth_balance"] = float(self.w3.from_wei(balance, "ether"))
            return True
        except Exception as e:
            wallet["error"] = str(e)
            return False

    def display_wallets(self):
        print(f"\n{Colors.BOLD}{'═' * 70}{Colors.RESET}")
        print(f"{Colors.BOLD}  📋 WALLET STATUS{Colors.RESET}")
        print(f"{Colors.BOLD}{'═' * 70}{Colors.RESET}")
        print(f"  {'#':<4} {'Address':<20} {'Claimed':<10} {'ETH Balance':<15} {'Status'}")
        print(f"  {'-' * 66}")

        ready_count = 0
        for w in self.wallets:
            addr_short = w["address"][:18] + "..."
            claimed = "YES ❌" if w["has_claimed"] else "NO"
            eth = f"{w['eth_balance']:.6f}"

            if w["has_claimed"]:
                status = f"{Colors.YELLOW}Already claimed{Colors.RESET}"
            elif w["eth_balance"] < 0.0005:
                status = f"{Colors.RED}Need ETH{Colors.RESET}"
            else:
                status = f"{Colors.GREEN}READY ✅{Colors.RESET}"
                ready_count += 1

            print(f"  {w['index']:<4} {addr_short:<20} {claimed:<10} {eth:<15} {status}")

        print(f"  {'-' * 66}")
        print(f"  {Colors.GREEN}Ready to claim: {ready_count}/{len(self.wallets)} wallet(s){Colors.RESET}")
        print(f"{Colors.BOLD}{'═' * 70}{Colors.RESET}\n")
        return ready_count

    def claim(self, wallet):
        self.stats["attempted"] += 1
        try:
            account = Account.from_key(wallet["private_key"])
            nonce = self.w3.eth.get_transaction_count(account.address)

            # Estimate gas price
            base_fee = self.w3.eth.get_block('latest')['baseFeePerGas']
            max_fee = self.w3.to_wei(MAX_GAS_GWEI, "gwei")
            priority = self.w3.to_wei(PRIORITY_FEE_GWEI, "gwei")

            tx = self.contract.functions.claim().build_transaction({
                "from": account.address,
                "nonce": nonce,
                "gas": GAS_LIMIT,
                "maxFeePerGas": max_fee,
                "maxPriorityFeePerGas": priority,
                "chainId": 1,
                "type": 2,
            })

            signed = self.w3.eth.account.sign_transaction(tx, wallet["private_key"])
            tx_hash = self.w3.eth.send_raw_transaction(signed.rawTransaction)
            tx_hex = tx_hash.hex()

            self.log(f"Wallet {wallet['index']} | TX: {tx_hex[:20]}...", "CLAIM")

            receipt = self.w3.eth.wait_for_transaction_receipt(tx_hash, timeout=180)

            if receipt["status"] == 1:
                gas_used = receipt["gasUsed"]
                gas_cost = self.w3.from_wei(gas_used * receipt["effectiveGasPrice"], "ether")
                wallet["claimed"] = True
                wallet["tx_hash"] = tx_hex
                self.stats["success"] += 1
                self.log(f"Wallet {wallet['index']} | CLAIMED! Gas: {gas_used} | Cost: {gas_cost:.6f} ETH", "SUCCESS")
                return True
            else:
                self.stats["failed"] += 1
                self.log(f"Wallet {wallet['index']} | TX FAILED (reverted)", "ERROR")
                return False

        except Exception as e:
            self.stats["failed"] += 1
            err = str(e)[:60]
            self.log(f"Wallet {wallet['index']} | Error: {err}", "ERROR")
            return False

    def run(self):
        self.banner()

        if not self.connect_rpc():
            return
        if not self.load_wallets():
            return

        # Check contract
        status = self.get_contract_status()
        if not status:
            self.log("Failed to read contract!", "ERROR")
            return

        print(f"{Colors.CYAN}{'─' * 70}{Colors.RESET}")
        print(f"  📊 CONTRACT STATUS")
        print(f"{Colors.CYAN}{'─' * 70}{Colors.RESET}")
        print(f"  Initialized:     {Colors.GREEN if status['initialized'] else Colors.RED}{status['initialized']}{Colors.RESET}")
        print(f"  Pool Remaining:  {Colors.MAGENTA}{status['pool_length']}{Colors.RESET} / 512")
        print(f"  Current Block:   {status['current_block']:,}")
        print(f"  Next Claim:      {status['next_block']:,}")
        print(f"  Cooldown Ended:  {status['cooldown_ended']}")
        print(f"  Deployer Only:   {Colors.RED if status['deployer_only'] else Colors.GREEN}{status['deployer_only']}{Colors.RESET}")
        print(f"{Colors.CYAN}{'─' * 70}{Colors.RESET}\n")

        if not status["initialized"]:
            self.log("Contract not initialized yet!", "ERROR")
            return
        if status["pool_length"] == 0:
            self.log("Claim pool is EMPTY!", "WARNING")
            return
        if status["deployer_only"]:
            self.log("Deployer-only mode is ACTIVE!", "ERROR")
            return

        # Check all wallets
        self.log("Checking all wallets...")
        for w in self.wallets:
            self.check_wallet(w)

        ready = self.display_wallets()
        if ready == 0:
            self.log("No wallets ready to claim!", "WARNING")
            return

        # Claim loop
        claimable = [w for w in self.wallets if not w["has_claimed"] and w["eth_balance"] >= 0.0005]

        self.log(f"Starting claim process for {len(claimable)} wallet(s)...")
        print()

        while claimable:
            status = self.get_contract_status()
            if not status or status["pool_length"] == 0:
                self.log("Pool empty! Stopping.", "SUCCESS")
                break

            current = status["current_block"]
            next_b = status["next_block"]
            cooldown_off = status["cooldown_ended"]

            can_claim = cooldown_off or (current >= next_b)

            if not can_claim:
                blocks_left = next_b - current
                est_sec = blocks_left * 12
                mins = est_sec // 60
                secs = est_sec % 60
                self.log(f"Cooldown active | Block {current:,} / {next_b:,} | Est: {mins}m {secs}s", "WAIT")
                time.sleep(CHECK_INTERVAL)
                continue

            wallet = claimable[0]
            self.log(f"Attempting claim with Wallet {wallet['index']} ({wallet['address'][:12]}...)", "CLAIM")

            success = False
            for attempt in range(1, MAX_RETRIES + 1):
                if attempt > 1:
                    self.log(f"Retry {attempt}/{MAX_RETRIES}...", "WARNING")
                    time.sleep(RETRY_DELAY)
                if self.claim(wallet):
                    success = True
                    break

            if success:
                claimable.pop(0)
                if claimable:
                    self.log(f"Waiting for next cooldown window...", "WAIT")
                    time.sleep(20)
            else:
                self.log(f"Wallet {wallet['index']} failed after {MAX_RETRIES} attempts. Skipping.", "ERROR")
                claimable.pop(0)

        # Final summary
        print(f"\n{Colors.GREEN}{Colors.BOLD}{'═' * 70}{Colors.RESET}")
        print(f"{Colors.GREEN}{Colors.BOLD}  🎉 CLAIM SUMMARY{Colors.RESET}")
        print(f"{Colors.GREEN}{Colors.BOLD}{'═' * 70}{Colors.RESET}")
        for w in self.wallets:
            if w["claimed"]:
                status = f"{Colors.GREEN}✅ CLAIMED{Colors.RESET}"
                tx = f" | TX: {w['tx_hash'][:20]}..."
            elif w["has_claimed"]:
                status = f"{Colors.YELLOW}⚠️  ALREADY CLAIMED (before bot){Colors.RESET}"
                tx = ""
            else:
                status = f"{Colors.RED}❌ NOT CLAIMED{Colors.RESET}"
                tx = ""
            print(f"  Wallet {w['index']}: {status}{tx}")

        print(f"\n  {Colors.CYAN}Stats: {self.stats['success']} success | {self.stats['failed']} failed | {self.stats['attempted']} total attempts{Colors.RESET}")
        print(f"{Colors.GREEN}{Colors.BOLD}{'═' * 70}{Colors.RESET}\n")


# ═══════════════════════════════════════════════════════════════════
# ═══════════════════════════════════════════════════════════════════
#                    CARA INSTALL DI TERMUX
# ═══════════════════════════════════════════════════════════════════
# ═══════════════════════════════════════════════════════════════════
"""

📱 STEP-BY-STEP INSTALL DI TERMUX (ANDROID)
════════════════════════════════════════════════════════════════════

【1】INSTALL TERMUX
─────────────────────────────────────────────────────────────────
• Download Termux dari F-Droid (BUKAN Play Store):
  https://f-droid.org/packages/com.termux/

• Atau install via APK:
  pkg install wget
  wget https://f-droid.org/repo/com.termux_118.apk

【2】UPDATE & INSTALL DEPENDENCIES
─────────────────────────────────────────────────────────────────
  pkg update && pkg upgrade -y
  pkg install python -y
  pip install web3

【3】DOWNLOAD SCRIPT
─────────────────────────────────────────────────────────────────
  cd ~
  curl -o bums_claim.py [URL_SCRIPT]
  # Atau copy paste isi file ini ke nano

【4】EDIT PRIVATE KEYS
─────────────────────────────────────────────────────────────────
  nano bums_claim.py

  Cari bagian PRIVATE_KEYS (sekitar baris 45-50):

  PRIVATE_KEYS = [
      "0x1234567890abcdef...",   ← GANTI INI
      "0xfedcba0987654321...",   ← GANTI INI
  ]

  Tekan: Ctrl + X → Y → Enter (save)

【5】JALANKAN BOT
─────────────────────────────────────────────────────────────────
  python bums_claim.py

【6】JALANKAN DI BACKGROUND (Opsional)
─────────────────────────────────────────────────────────────────
  # Install screen
  pkg install screen -y

  # Buat session baru
  screen -S bums

  # Jalankan bot
  python bums_claim.py

  # Detach (biar jalan di background)
  Tekan: Ctrl + A lalu D

  # Cek bot yang jalan
  screen -r bums

════════════════════════════════════════════════════════════════════
                    TIPS & TROUBLESHOOTING
════════════════════════════════════════════════════════════════════

❓ Error: "No module named 'web3'"
   → pip install web3

❓ Error: "All RPC connections failed"
   → Cek koneksi internet
   → Coba ganti RPC_URLS di script

❓ Error: "insufficient funds"
   → Wallet butuh lebih banyak ETH untuk gas
   → Naikkan MAX_GAS_GWEI jika network sibuk

❓ Bot stuck di "Waiting for cooldown"
   → NORMAL! Cooldown ~90-110 blocks (~18-22 menit)
   → Biarkan saja, bot akan auto-claim saat cooldown reset

❓ Mau cek status tanpa jalankan bot?
   → Bisa cek di Etherscan:
     https://etherscan.io/address/0x0cbc01c5d4554b16bdae8ee81119d0ac065c5791
   → Klik "Read Contract" → hasClaimed → masukkan address wallet

════════════════════════════════════════════════════════════════════
                      PERHITUNGAN BIAYA
════════════════════════════════════════════════════════════════════

• Gas per claim: ~150,000 - 250,000 gas
• Harga gas: ~10-50 Gwei (fluktuatif)
• Biaya per claim: ~0.0005 - 0.002 ETH

Contoh:
  5 wallet × 0.001 ETH = 0.005 ETH total
  10 wallet × 0.001 ETH = 0.01 ETH total

⚠️  Selalu sisakan extra ETH untuk fluktuasi gas!

════════════════════════════════════════════════════════════════════
"""

if __name__ == "__main__":
    try:
        bot = BumsClaimBot()
        bot.run()
    except KeyboardInterrupt:
        print(f"\n{Colors.YELLOW}👋 Bot stopped by user.{Colors.RESET}")
    except Exception as e:
        print(f"\n{Colors.RED}💥 Fatal error: {e}{Colors.RESET}")
