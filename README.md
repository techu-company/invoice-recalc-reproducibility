# invoice-recalc-reproducibility

Qiita / Zenn の記事「過去の請求を再計算したら、金額が変わった。それはバグなのか？」の検証コードです。

- Qiita: https://qiita.com/TechU_Engineering/items/7967df68be8a0890fc1b
- Zenn: https://zenn.dev/techu_jp/articles/0f4645606f8838

記事のために TECHU Solutions が用意した架空の請求システムです。実在のシステムではなく、税務・会計上の助言でもありません。

## 環境

- WSL2 Ubuntu 24.04、PostgreSQL 16.16（パッケージ `postgresql-16`）
- Python 3、`python3-psycopg`（psycopg 3.1）、`python3-pytest`（pytest 7.4）
- PostgreSQL 18 以降の機能（`WITHOUT OVERLAPS`、`FOR PORTION OF`）は使っていません

## 実行

```bash
A11_DB=<テスト用に作ったデータベース> bash run.sh
```

> [!WARNING]
> `schema.sql` は最初に `DROP SCHEMA IF EXISTS a11 CASCADE` を実行します。必ずこの検証のために作ったデータベースで実行してください。`A11_DB` に既定値はありません。必要な権限はそのデータベースでの `CREATE` だけで、スキーマ `a11` の外には触れません。

`output.txt` は 2026年12月14日の実行結果です（2回実行して同じ出力。テストの実行時間は `<t>` に置き換えています）。

## ファイル

| ファイル | 内容 |
|---|---|
| `schema.sql` | 単価マスタ（有効時間と記録時間の2軸）、発行済みレコード（追加のみ）、再計算、差額調整 |
| `calculators.py` | 2つの税額計算。V1 は明細ごとに切捨て、V2 は税率ごとに1回切捨て |
| `fixture.py` | 1枚の請求書のタイムラインを組み立てる |
| `test_reproduce.py` | E1〜E3 の4件のテスト |
| `show.py` | 記事に載せた数字（2×2 の表）を出力する |
| `run.sh` | `show.py` と pytest を実行し、`output.txt` と同じ形式で出力する |

## タイムライン

| 日時 | 出来事 |
|---|---|
| 2023-09-01 | 単価を登録（A・B 105円で10%、C・D 112円で8%） |
| 2023-09-30 | 請求書 INV-2309 を V1 で発行（税額36円、合計470円） |
| 2023-10-01 | 計算ロジックを V2 に切り替え（想定のタイムライン。テストは V1・V2 を直接呼び出し、デプロイの切り替えは再現していません） |
| 2023-11-10 | A の単価を100円に訂正。2023-09-01 にさかのぼって適用 |
| 2026-12-14 | クエリで使う「現在」 |

## 結果

| 入力＼計算 | V1 | V2 |
|---|---:|---:|
| 発行時点の認識（A = 105円） | 470 | 472 |
| 現在の認識（A = 100円） | 465 | 466 |

| テスト | 確かめていること |
|---|---|
| `test_e1_known_at_issue_vs_known_now` | 同じ請求日でも、発行時点の認識では A = 105円、現在の認識では100円。2×2 の4つの金額 |
| `test_e2_same_input_same_rule_different_calculator` | 単価の訂正後も、発行済みの明細は発行時点の認識と同じ。V1 は470円、V2 は472円 |
| `test_e2_recalculate_with_recorded_version` | `calc_version` に記録したバージョンを呼び出せて、発行済みの金額が出る（fixture は発行時の金額を V1 自身で作っているので、V1 の正しさの独立した確認ではない） |
| `test_e3_issued_record_survives_and_adjustment_is_separate` | マスタ訂正後も発行済みは470円。`UPDATE`・`DELETE` は拒否。再計算は別テーブル。仮の差額調整（+2円、承認は DB の外で行う前提）は別の行で、同じ `(invoice_no, adjustment_key)` の2行目は拒否。V1 の請求書が誤りだったという意味ではない |

## 制限

- fixture は1つ、請求書は1枚です。このシナリオを示すもので、設計の安全性を証明するものではありません。
- `calc_version` で金額を再現できるのは、V1 が同じ Python のまま `CALCULATORS` に残っているからです。依存ライブラリの変化は確かめていません。
- 差額を訂正すべきかどうか、どう扱うかは、業務・会計・税務の判断です。差額調整の行は、その判断をどこに記録するかを示すだけです。
- 追加のみのトリガーが止めるのは行単位の `UPDATE` と `DELETE` だけです。`TRUNCATE`、テーブルの所有者、スーパーユーザーは回避できます。帳簿保存の要件を満たす仕組みではありません。
- `UNIQUE (invoice_no, adjustment_key)` が止めるのは同じキーの二重登録だけです。別のキーで同じ差額を記録することは止めず、承認も確認しません。
- バイテンポラルの DDL は簡略化しています。期間の重なりを防ぐ制約はなく、as-of のクエリは請求書の明細だけでなく、その日に有効なすべての品目を読みます。

## ライセンス

MIT License（`LICENSE`）

`figures/` は記事で使った図（PNG）です。
