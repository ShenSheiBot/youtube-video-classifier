# YouTube ゲーム動画 AI 分類ツール

Google Gemini AI を用いて YouTube ゲーム動画を学術研究フレームワークに基づき自動分類するツールです。

## 概要

「Youtube Research Categories draft, v5.1」スプレッドシートで定義された分類体系に従い、動画を3つの軸で分析します：

| 分析軸 | 内容 | 選択肢例 |
|--------|------|----------|
| **形式分析** (Formal Analysis) | 動画の制作方法 | Game, Live-action, Animation, Mixed |
| **内容分析** (Content Analysis) | 動画の内容 | Walkthrough, Tournament, Speedrunning, Opinion/Review 等 |
| **価値評価** (Values) | 動画の目的 | Entertainment, Informative, Promotional, Comedic |

詳細な分類定義は [`docs/Youtube Research Categories draft, 5.1.xlsx`](docs/Youtube%20Research%20Categories%20draft,%205.1.xlsx) を参照してください。

## セットアップ

### 必要環境

- Python 3.10 以上
- Google AI API キー（[Google AI Studio](https://aistudio.google.com/apikey) で取得）

### インストール

```bash
pip install -r requirements.txt
```

### API キーの設定

**方法 1：環境変数（推奨）**

```bash
export GOOGLE_API_KEY="your-api-key"
```

**方法 2：ソースコード直接編集**

`video_analyzer_complete.py` 22行目の `API_KEY = ""` にキーを入力。

## 使い方

```bash
# デフォルトのサンプル動画を分析
python3 video_analyzer_complete.py

# 動画を指定して分析
python3 video_analyzer_complete.py --videos "https://www.youtube.com/watch?v=VIDEO_ID"

# 複数動画を同時分析
python3 video_analyzer_complete.py --videos "URL1" "URL2" "URL3"

# 高解像度モード（コスト3倍、精度向上）
python3 video_analyzer_complete.py --high-res --videos "URL"

# キャッシュ情報を確認
python3 video_analyzer_complete.py --show-cache

# キャッシュをクリア
python3 video_analyzer_complete.py --clear-cache
```

### オプション一覧

| オプション | デフォルト | 説明 |
|-----------|-----------|------|
| `--videos URL ...` | サンプル8本 | 分析対象の YouTube URL |
| `--max-workers N` | 3 | 並列スレッド数 |
| `--retry N` | 2 | 失敗時のリトライ回数 |
| `--output FILE` | `video_analysis_parallel_results.json` | 出力ファイル名 |
| `--high-res` | off | 高解像度モード |
| `--no-checkpoint` | off | チェックポイント機能を無効化 |
| `--clear-cache` | off | キャッシュをクリアして再開 |
| `--show-cache` | off | キャッシュ情報を表示して終了 |

## 出力

分析結果は3つの形式で出力されます：

- **JSON** — 全分類情報を含む完全なデータ
- **CSV** — 他ツールへのインポート用
- **Excel (.xlsx)** — Results / Summary 等の複数シートを含むレポート

出力例は [`examples/`](examples/) ディレクトリを参照してください。

## コスト目安

Gemini 2.5 Flash（デフォルト・低解像度モード）使用時：

| 動画の長さ | 推定コスト |
|-----------|-----------|
| 10分 | ~$0.02 |
| 30分 | ~$0.06 |
| 1時間 | ~$0.11 |
| 1時間超 | ~$0.11（先頭1時間のみ分析） |

## 主な機能

- **Gemini 2.5 Flash** による構造化出力（Pydantic スキーマ強制）
- **並列処理** による高速分析
- **チェックポイント** による中断・再開サポート
- **コスト最適化** — 低解像度デフォルト、1時間上限

## プロジェクト構成

```
├── video_analyzer_complete.py   # メインスクリプト
├── requirements.txt             # Python 依存関係
├── docs/
│   └── Youtube Research Categories draft, 5.1.xlsx  # 分類フレームワーク定義
├── examples/
│   ├── video_analysis_parallel_results.json   # 出力例（JSON）
│   ├── video_analysis_parallel_results.csv    # 出力例（CSV）
│   └── video_analysis_parallel_results_report.xlsx  # 出力例（Excel）
└── README_CN.md                 # 中国語ドキュメント
```

## ライセンス

MIT License
