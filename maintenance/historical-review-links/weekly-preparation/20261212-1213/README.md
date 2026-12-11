# 12/12（土）・13（日）出走予定馬：回顧見直し・紐付け準備

## 今回の結果

- JRA公式72レース、掲載977頭、取消3頭を除く974頭を一覧化。土曜481頭・日曜493頭。日曜は枠順未確定の資料も含むため馬番を補っていない。
- 公開JSONに馬データがある588頭・4,128回顧を対象化。残る386頭は「公開JSONに馬データなし」であり、DBにないと断定していない。
- S/Dの1,347回顧を本文で機械抽出し、該当192件を確認。新規評価見直し106件を承認待ちで整理。従来38候補・保存済み58件の承認履歴を尊重し、イスキオスの既存候補は重複提案していない。抽出されない本文まで全件適正と確認したわけではない。
- 新規紐付け506件・205頭を[第85バッチ](../../batch-085/README.md)に準備。全体回顧メタデータの矛盾3件を除外。
- 全範囲の未紐付け照合保留は868件。本人着順不足、同名レース複数候補、過去出馬表不足、本人識別アンカー矛盾等は決め打ちしない。新馬/メイクデビュー回顧は既存マッチャーの対象外で、勝手に紐付けていない。
- DB読み取り0・書き込み0、評価・アプリデータ・公開索引・採点式・予想スナップショットの変更なし。無料枠も消費していない。

[**原文付き評価候補106件**](GRADE-CANDIDATES.md) ／ [候補JSON](grade-candidates.json) ／ [974頭の確認状況](runners-status.json) ／ [全保留理由](all-held-cases.json) ／ [確認した本文192件](grade-screening-log.json)

## 根拠と限界

公開元のexportedAtは`2026-12-11T08:56:45.178Z`。公式出馬表72ページと追加の完全出走履歴261頭を通常HTTPで1件ずつ取得し、全応答200・本文と馬名・履歴件数を検証。403や再試行はなし。既存完全履歴も再利用し、588頭のうち488頭分の履歴を照合入力に利用。履歴なしの100頭は今回の未紐付け対象に該当しない馬を含む。

公式の完全出走履歴→本文の本人着順・コース・元の開催日等→アプリ側の実際の過去出馬表の存在で照合。配列順・消去法では決めない。公式週末出馬表は準備専用であり、本番raceDaysへ取り込んでいない。旧データの馬名・日付不一致等も残している。

[sources-manifest.json](sources-manifest.json)にURL・取得時刻・HTTP状態・SHA256・生応答gzipを保存。[merged-histories.json](merged-histories.json)に再利用分を含めた履歴、[cached-provenance.json](cached-provenance.json)に再利用元を保存。第85バッチの237履歴は新規馬または採用馬の根拠であり、今回のHTTP取得261頭とは別集計。

## 再開と16:30引継ぎ

1. 次のバッチは086。第85を再生成せず固定計画・ハッシュを利用する。現在保存累計24,811件、新規準備506件、従来の変更済み回顧保留5件を合わせ未適用511件。
2. 次の許可済み反映は12/12 16:30 JST。今回の手動作業でDBには接続しない。反映時は停止フラグ確認、対象馬のみ少量ずつ最新本文・評価・配列・updateTimeを照合。差分は上書きせず保留。DBエラー1回で以後停止。安全な上限・16:50終了を守る。
3. まず`all-held-cases.json`の本人着順不足・同名候補・資料矛盾を追加根拠で見直す。`runners-status.json`の公開JSON未収録386頭は次の公開JSON更新後に再確認。取得済み261頭は再取得せず保存済み本文を使う。メトロポリターナの取得除外を継続。
4. 評価候補は全件承認待ち。ユーザー承認後のみ別の評価更新手順で処理し、紐付けの適用と混同しない。回顧Fは能力を評価しにくい場合の提案であって能力不足ではない。

## オフライン再現・検証

```sh
python -c "import gzip,pathlib; pathlib.Path('/tmp/weekend-master.json').write_bytes(gzip.open('maintenance/historical-review-links/weekly-preparation/20261212-1213/target-master.json.gz','rb').read())"
node scripts/plan-historical-review-links.cjs --master /tmp/weekend-master.json --histories maintenance/historical-review-links/weekly-preparation/20261212-1213/merged-histories.json --out /tmp/weekend-matching.json
node scripts/preview-historical-review-backlog.mjs
node --test tests/historical-review-matcher.test.mjs tests/historical-review-backlog.test.mjs
```

マッチャー509件から全体回顧矛盾3件を除いた506件を固定化。既存84バッチとの重複・対象占有・公式根拠再現・本人着順・コース・馬場・メタデータ整合性を既存prepareスクリプトで確認。テスト10件成功。再現はネット・DB不要。
