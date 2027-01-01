# 2027/1/2 06:49 Notion承認評価保存

最新main 626c7f7、AGENTS.mdなし、承認手順/候補53件/ページ53行/completed21件/過去成功レシート/停止フラグfalseを確認。指定台帳の実承認応答を取得しプレビュー。直前にチェックを再取得し既存スクリプトで--apply、共有queue.lock・期限・10頭上限を遵守。

今回10頭10件を条件付き保存、Notion台帳累計31件。DB読10・書10・エラー0。本文・紐付け・配列順・採点式・保存予想不変。変更前gzip・commit生応答・承認観測・成功結果を保存。追加DB読取0。10頭上限のため同回の追加適用は行わない。

表示が登録提案から変わった8候補は保留。既存RG-52dd728205d4/RG-3dc1e72c1551に加えRG-01b665cd679b/RG-c2b3e82c9d65/RG-e5b968436999/RG-fe0c7d52bf3b/RG-fb69277f4f49/RG-137d920102f5。編集版を自動採用せず再確認待ち。原本変更/手動移動の既存保留は維持。上限で繰越11頭。未保存は22候補（編集8件を含む）を新しい派生pendingへ保持しlatestを切替え、旧候補・承認履歴は不変。

成功10件だけpublish-notion-grades.mjsで公開ZIPへ反映、追加読取0。公開配信確認はpublic-verification.json、Notion表示戻しはnotion-update-results.jsonへ保存する。表示更新失敗時もcompletedから修復しDB再適用しない。

承認の初回・直前実応答は隣接check-2027-01-01T21-49-34-744Z等のcheck記録を参照（result/approval-evidenceが保存判断に用いた正本）。実際の実行フォルダ/時刻はresult.jsonを正とする。
