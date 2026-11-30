# 第75バッチ：紐付け準備（2026年11月29日）

19頭の公式プロフィールを取得し、馬名が一致し、保存済み出馬表の最新日付まで履歴を確認できた16頭から142件を追加。照合根拠を再現し、全75バッチ24,715件の公式根拠をオフラインで再検証した。DB読み書き0件。保存済み24,296件、未保存419件。

保留は84件・17頭。公式一致なし14件、複数候補20件、一般名で自馬着順不足17件、アプリ出馬表不足8件、公式履歴が最新出走まで未掲載25件。シンフォーエバーとダブルメッセージは後日、11/28を含む履歴を再確認。別途、ブルーヴンウィナー（公式プロフィールはプルーヴンウィナー）は表記差を保留。未確認7,265頭と保留再確認一覧3,337頭には重複がある。

次回はハグから回顧数順。先行の表記差・重複と新規の表記差・履歴更新待ちは個別に再確認する。DB適用は別の実施指示後に行う。直前の11/30出走馬の承認済み評価修正54件と今回の対象19頭に重複はない。

## 根拠と再現

- `plan.json` は固定候補。 `held-cases.json` と `identity-holds.json` は保留の根拠。
- `source-responses.json.gz` はJRA公式プロフィールから抽出した馬名・結果表。 `sources-manifest.json` に元応答・抜粋のハッシュと、レース結果からプロフィールをたどった経路を記録した。
- `master-selection.json.gz` は公開ZIPから抽出した全対象馬レコードと対象馬を含む出馬表。 `master-source.json` に基準コミットとハッシュを記録した。
- gzipを展開し、プロフィールの `files[].content` をBase64デコードして `raw/<files[].name>` へ置き、`urls` を `urls.json`、`capturedAt` を `captured-at.txt` に保存。`python3 parse-history.py <作業ディレクトリ> <histories.json>` で履歴を再現し、`scripts/plan-historical-review-links.cjs` へ保存マスターとともに渡す。
- `offline-replay-audit.json` に再現結果。全バッチの再検証は `node scripts/run-historical-review-queue.mjs --limit-horses 2000`。
