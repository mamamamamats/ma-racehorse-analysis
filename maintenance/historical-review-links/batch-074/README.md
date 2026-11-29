# 第74バッチ：紐付けの準備のみ（2026年11月29日）

25頭・275件を追加準備。DB読み取り・書き込み0件。保存済み累計24,296件は不変。以前の本文変更保留2件と合わせ、全体の未保存候補は277件。

公式の完全履歴27頭分を取得し、回顧本文・コース・自身の着順・保存済み出馬表と照合した。配列順や消去法による紐付けは行わない。101件は公式一致なし38件、複数候補17件、一般名かつ自身の着順不足29件、アプリ出馬表不足17件として保留。馬名表記差2頭とケープアグラスの重複レコード1頭も別途保留。全馬の照合完了ではない。

## 根拠と再現確認

- `plan.json`：固定候補275件。既存計画は上書きしない。
- `source-responses.json.gz`：公式履歴・検索・出馬表への参照経路の生応答。`sources-manifest.json`にファイル別ハッシュと取得数。
- `master-selection.json.gz`：元ZIPから対象の全レコードと出馬表を抽出。正規化馬名の重複レコードも保持。元ZIPのコミット・ハッシュ・更新時刻は`master-source.json`。
- `offline-replay-audit.json`：生応答から27履歴を再生成し、候補275件のraceId・本文・評価・順序・公式証拠を再現確認。
- `identity-holds.json`、`record-collision-holds.json`、`held-cases.json`：保留理由。
- `run-summary.json`：集計と次回候補。次はアイファーモービルから。表記差・重複3頭の反復取得を避け、別途確認待ちとする。

再現時はgzip内のfiles[].name/contentを作業ディレクトリへ展開し、`collect-jra-history-sources.cjs`でsourcesを再収集、`plan-historical-review-links.cjs`で保存マスターと照合する。固定計画そのものは再生成しない。全バッチのオフライン確認は `node scripts/run-historical-review-queue.mjs --limit-horses 2000`（--apply禁止）。

## 再開時の注意

最新指示は準備のみ。Firestore接続、queue apply、停止フラグ解除、公開索引更新は行わない。DB更新は別の実施指示を受けてから、最新回顧本文・updateTimeと保存前バックアップを確認する。回顧本文・SABCD評価・順序・採点式・予想スナップショットは今回変更していない。
