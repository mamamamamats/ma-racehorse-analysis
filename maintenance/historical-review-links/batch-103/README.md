# 第103バッチ：グランツローゼの新馬1件（準備のみ）

2024/11/9 東京5R 芝1800m、本人5着、日付付き回顧・公式完全履歴・アプリ出馬表を照合。DB未反映。回顧C・本文・順序は変更しない。

完全履歴2頭は20261210-0900から再利用。公式生応答gzipとハッシュを同梱し、matching-master.json.gzに今回の公開JSONから対象2頭と出馬表を固定保存。`node maintenance/historical-review-links/batch-103/verify-preparation.mjs`で厳密な公式表復元、計画再現、模擬適用を再検証できる。HTTP/DBアクセス不要。

[本日の原文付き保留・再開手順](../daily-maintenance/20261217-0900/README.md)。レジストリの不変ハッシュを確認し、最新DBの本文/評価/順序/updateTimeを対象馬だけ照合して適用する。停止中は解除しない。エラー時は以後のDB操作停止。
