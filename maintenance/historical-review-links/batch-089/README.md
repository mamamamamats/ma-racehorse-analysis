# 第89バッチ：5頭12回顧・準備のみ

DB読み書き0件。ロードスタニング2、アレックスケー2、ウインドオブヘヴン3、カレンハウ2、カーボフリオ3件。本文・評価・配列順は変更しない。

[固定計画](plan.json) ／ [完全公式履歴](official-histories.json) ／ [生応答・ハッシュ](sources-manifest.json) ／ [固定マスター](matching-master.json.gz) ／ [照合全件](matching-plan.json) ／ [当日の報告と評価候補](../daily-maintenance/20261213-1300/README.md)。

オフライン再現検証：`node maintenance/historical-review-links/batch-089/verify-preparation.mjs`。16:30の別タスクで最新DB内容とupdateTimeを照合してから適用する。日中はapplyしない。
