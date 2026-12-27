# Notionで評価見直しを承認する

ユーザー依頼：「この評価見直し候補をNotionに記載するようにしてくれませんか?、承認ボタンみたいなの作って押したら承認してDB更新できるように」

[承認ページ](https://app.notion.com/p/443814ebf369813ebef4f36416bf2bff)／[承認台帳](https://app.notion.com/p/443814ebf369812b8835e02d6d94b172?v=443814ebf36981a0bcd4000cfdfdc30b)

- データソース `collection://443814eb-f369-81ad-b7c2-000b2dc60ad6`。今回の未承認20件を原文全文・理由・提案評価が同じ行にある形で登録。候補ID保持。既承認210件は除外。
- 「承認してDB更新」のチェックをユーザーが付けた行に限り、登録済み提案評価へのDB変更を許可したものとして扱う。エージェントはチェックを付けない。ページ本文のチェックや他DBのチェックは許可にならない。
- 即時Webhook/Notionネイティブボタンではなく、1時間ごとの条件確認。新たな未承認候補も日中準備からこの台帳へ追加する。日中準備自体はDB0を継続。
- 承認する提案を変更する場合、別バージョンとして再提示・再承認する。既存行の原文・提案を編集したままのチェックは保留。保存済みチェックを外しても取り消さない。
- Notion既存の「映像回顧」や移行テストは本運用対象外。これらへの包括的なDB書込許可ではない。

## 承認確認の実行手順

1. 最新main・AGENTSの有無・既承認記録・db-write-pause.jsonを確認。停止フラグは勝手に解除しない。共有 `.local/historical-review-links/queue.lock` がある場合は他処理に干渉せず保留。16:15〜16:50 JSTはDB操作しない。8分上限、最大10頭/回、1頭につき読1・条件付き書1。無料枠エラー等の最初のエラーで全DB停止・自動リトライ禁止。
2. Notion fetchで上のデータソースを確認し、query_data_sources の rowsモードで `承認してDB更新=true` の行を取得（filterのpropertyTypeはcheckbox、operatorはcheckbox_is、valueはexactのtrue）。全プロパティを保持し、ページ送りがある場合は必要な範囲を取得。接続・取得不能ならDBへ進まない。承認のない回はDB0で静かに終了する。
3. コネクタから実際に返った行を変えず、`{dataSourceUrl,observedAt:取得時刻ISO,rows:返った行配列}` としてローカルファイルに保存する。返却形式はinitial-observation.jsonを参照。`承認してDB更新` は `__YES__` / `__NO__`。真偽を勝手に変換して承認を捏造しない。取得元URLと返答原文も実行記録へ保存。将来再実行に古い初回観測を流用しない。
4. `node scripts/notion-grade-approvals.mjs --evidence <観測ファイル>` でプレビュー。候補ID・ページID・原文・現在/提案評価・理由・確信度・SHA256を登録済み candidates.json / rows.json と照合。未知/変更/重複/10分より古い観測は保留。`completed.json` の保存済み候補はDB再読取せずNotion表示だけ修復する。
5. チェックはDB更新の明示承認なので追加チャット承認は不要。プレビューの未処理更新がある場合だけ、直前のNotionチェックを再取得して観測を更新し `node scripts/notion-grade-approvals.mjs --evidence <新しい観測ファイル> --apply`。共有ロック、停止フラグ、時刻ガードをスクリプトが検証。本文・評価・紐付け等の元の回顧全体の完全一致が1件のときだけ eval を変更、最新updateTime条件付きcommit。手動紐付け移動・原文変更・同一回顧重複は再確認待ち。未知型を落とさずFirestoreの生races配列を保持。
6. run-*/ に承認観測、固定plan、変更前gzip、commit生応答gzip、resultを保存。completed.jsonで二重適用を防ぐ。中断runがある場合はレシートを点検・整合確認するまで新規DB操作禁止。成否不明のcommitは再試行しない。
7. 保存レシートがあるrunだけ `node scripts/publish-notion-grades.mjs maintenance/review-grade-audit/notion-approvals/run-XXXXXX`。保存確認済みのevalだけ公開ZIPへ反映。本文・紐付け・順序・他馬/レース/メモ・予想スナップショット等を保持、対象馬の更新時刻を付与。公開原文が変化していれば上書きせず保留。DB全件再エクスポート/追加DB読取は禁止。差分検証・commit/push後、Pages公開ZIPを取得して対象評価とハッシュを検証する。公開確認が遅れるならDB保存と公開待ちを分けて記す。
8. 成功レシートにある行だけNotion update_pageで「反映状態=保存済み」「保存日時=commitTime」「反映結果=候補ID/変更前→後/レシートURL/公開確認状況」を戻す。元の現在評価・提案・原文は履歴として保持し、承認チェックは勝手に変更しない。競合は「再確認待ち」、DBエラーは「エラー停止」。Notion側の更新失敗でDBを再実行せず、completed.jsonのレシートから後で表示だけ直す。
9. latest.jsonの未承認ファイルは、保存済みIDを除いた**新しい派生ファイル**へ切り替える。旧候補/承認履歴を改変しない。Notionで承認済みだがDB未保存の候補も明示して保留保持。日中準備の未承認再提案を防ぐ。今回/累計・DB読書・エラー/保留・Notionリンクを簡潔に報告する。変更のない回は通知不要。

## 日中の候補追加（DB0）

`node scripts/export-notion-grade-candidates.mjs` は未登録候補とNotion create_pagesのペイロードを出す。既登録IDの内容を変更しない。Notionデータソースをfetch、同じ候補IDの有無を確認してから未登録分だけ作成。取得結果が不明なら再作成前に照合し重複防止。Notion create_pagesは一括、1候補1行、回顧原文を同じ行のプロパティに全文保持。保存成功した候補だけ candidates.json に追加し、返ったページID/URL/プロパティを rows.json に追記。既存承認チェック・状態・反映結果は上書きしない。Notion追加不能でもGitの準備成果は保存し、未同期IDを引継ぐ。

## 初回確認

20件全行をNotionから読み戻し、原文・提案評価・候補ID・SHA256一致、全て未チェックを確認。実DBの承認を捏造した動作テストは行わない。オフライン/模擬DBのテストで、未承認0アクセス、手動移動保護、条件付き更新、初回エラー停止、二重適用防止を検証。初回の実DB読み書き0件。
