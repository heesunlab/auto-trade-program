"""
Upbit API 연결 확인 스크립트.
실행: python scripts/check_api.py

- Public API (현재가): API 키 없이도 확인 가능
- Private API (잔고): API 키 필요
"""
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from config.settings import config
from exchange.upbit import UpbitExchange


def main():
    print("=" * 50)
    print("  Upbit API 연결 확인")
    print("=" * 50)

    ex = UpbitExchange(
        access_key=config.exchange.access_key,
        secret_key=config.exchange.secret_key,
    )

    # 1. Public — 현재가
    print("\n[1] 현재가 조회 (Public API)")
    try:
        ticker = ex.fetch_ticker("BTC/KRW")
        print(f"    BTC/KRW 현재가: ₩{ticker['last']:,.0f}")
        print("    ✓ Public API 정상")
    except Exception as e:
        print(f"    ✗ 실패: {e}")
        return

    # 2. Private — 잔고
    print("\n[2] 잔고 조회 (Private API — API 키 필요)")
    if not config.exchange.access_key or not config.exchange.secret_key:
        print("    ⚠ API 키 미설정 — .env 파일에 UPBIT_ACCESS_KEY / UPBIT_SECRET_KEY 입력 후 재실행")
        return

    try:
        balance = ex.fetch_balance()
        print(f"    KRW 잔고: ₩{balance.krw:,.0f}")
        if balance.assets:
            for coin, qty in balance.assets.items():
                print(f"    {coin}: {qty}")
        print("    ✓ Private API 정상")
    except Exception as e:
        print(f"    ✗ 실패: {e}")
        print("    → API 키 또는 IP 허용 설정을 확인하세요.")

    print("\n" + "=" * 50)


if __name__ == "__main__":
    main()
