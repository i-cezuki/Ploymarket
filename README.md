# Poly-Split Arb (PSA) Bot

Polymarket の予測市場における CTF Split/Merge 構造的裁定取引ボット。

オーダーブック上で `Yes価格 + No価格 ≠ 1.00` となる価格乖離を検知し、デルタニュートラルで利益を得る。

## 仕組み

### Split Arb（Yes bid + No bid > 1.0 の場合）
1. USDC を CTF の `splitPosition` で Yes + No トークンに分割
2. 両方のトークンをオーダーブックの bid にぶつけて売却
3. 売却額の合計 > 1 USDC → 差額が利益

### Merge Arb（Yes ask + No ask < 1.0 の場合）
1. オーダーブックから Yes + No を ask で購入
2. CTF の `mergePositions` で Yes + No → USDC に統合
3. 1 USDC > 購入額の合計 → 差額が利益

## セットアップ

### 1. Polygon ウォレット準備

MetaMask 等でウォレットを作成し、秘密鍵を取得する。

### 2. Polymarket API キー取得

1. [Polymarket](https://polymarket.com) にウォレットを接続してアカウント作成
2. CLOB API の認証情報は `py-clob-client` が初回接続時に自動生成
   - あるいは API ドキュメントに従い手動で取得

### 3. USDC.e 入金

Polygon ネットワーク上の USDC.e (0x2791Bca1f2de4661ED88A30C99A7a9449Aa84174) をウォレットに入金。
- ブリッジ: [Portal Bridge](https://portalbridge.com/) 等
- MATIC もガス費用用に少額（0.5 MATIC 程度）必要

### 4. 環境構築

```bash
# リポジトリクローン
git clone <repository-url>
cd Ploymarket

# 依存パッケージインストール
pip install -r requirements.txt

# 環境変数設定
cp .env.example .env
# .env を編集して秘密鍵・RPC URL を設定
```

### 5. .env ファイル設定

```
PRIVATE_KEY=your_private_key_without_0x_prefix
POLYGON_RPC_URL=https://polygon-mainnet.g.alchemy.com/v2/YOUR_KEY
FUNDER_ADDRESS=0xYourWalletAddress
```

推奨 RPC プロバイダー:
- [Alchemy](https://www.alchemy.com/) (無料枠あり)
- [Infura](https://infura.io/) (無料枠あり)
- Public: `https://polygon-rpc.com` (レート制限あり)

### 6. 初回セットアップ（トークン承認）

```bash
python -m scripts.setup_approvals
```

CTF コントラクトと Exchange コントラクトに対する USDC・トークンの approve トランザクションを送信する。初回のみ必要。

## 使い方

### ドライラン（監視のみ）

```bash
python main.py --dry-run
```

実際の取引は行わず、裁定機会の検知とログ出力のみ行う。まずはこのモードで動作確認を推奨。

### 本番実行

```bash
python main.py
```

### 設定変更

`config/settings.py` で以下のパラメータを調整可能:

| パラメータ | デフォルト | 説明 |
|---|---|---|
| `MIN_PROFIT_THRESHOLD` | 0.005 (0.5%) | 最小利益率 |
| `MAX_TRADE_SIZE_USDC` | 50 | 1取引あたり最大額 |
| `MIN_TRADE_SIZE_USDC` | 5 | 1取引あたり最小額 |
| `GAS_BUFFER_USDC` | 0.05 | ガス費用バッファ |
| `SCAN_INTERVAL_SECONDS` | 3 | スキャン間隔 |
| `MIN_ORDERBOOK_DEPTH_USDC` | 20 | 最小板深度 |

## 技術的注意事項

- **手数料**: Polymarket の多くのマーケットは手数料ゼロ。暗号通貨マーケット(15分)のみ最大1.56%の taker 手数料あり（対象外とする）
- **ガス費用**: Polygon 上で $0.01-0.05 程度。Split/Merge はオンチェーン操作のため計算に含める
- **Neg-Risk マーケット**: マルチアウトカムマーケットは別の Exchange を使用。本ボットはバイナリマーケットに特化
- **レースコンディション**: 他ボットとの競合を考慮し、FOK オーダーで「取れなければキャンセル」を徹底
- **片約定リスク**: Merge Arb で片方だけ約定した場合、残りをキャンセルしてポジションを市場で処分

## ファイル構成

```
Ploymarket/
├── README.md                  # このファイル
├── requirements.txt           # 依存パッケージ
├── .env.example               # 環境変数テンプレート
├── .gitignore
├── config/
│   └── settings.py            # 設定値
├── src/
│   ├── clob_client.py         # Polymarket CLOB API ラッパー
│   ├── ctf_client.py          # CTF コントラクト操作
│   ├── market_scanner.py      # マーケットスキャナー
│   ├── arb_detector.py        # 裁定機会検知
│   ├── executor.py            # 取引実行エンジン
│   └── logger.py              # ロギング・P&L追跡
├── main.py                    # メインループ
└── scripts/
    └── setup_approvals.py     # 初回トークン承認
```
