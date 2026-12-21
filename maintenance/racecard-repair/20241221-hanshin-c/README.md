公開サイトのHTML・ZIP・manifest・新しい月別チャンクがローカル修正ファイルとSHA256一致することを確認済み。[公開確認](public-verification.json)。

# 2024/12/21 京都11R 阪神Cの出馬表を復元

ユーザーからの修正依頼に基づく対象限定の修復。18頭全ての馬名が `x` または空白の値としてFirestore・公開ZIP・月別アーカイブ・初期データに保存されていた。文字化け等の表示処理の問題ではない。保存元のクラスもOP（初期データは未勝利）で、実際のGⅡと異なっていた。仮名が最初に保存された経緯までは断定しない。

2024年は京都で代替開催。スポーツナビの[12月日程](https://sports.yahoo.co.jp/keiba/schedule/monthly/?year=2024&month=12)内の実リンクから[阪神カップ結果](https://sports.yahoo.co.jp/keiba/race/result/2408070711)を確認し、18頭の馬番・枠番・馬名とGⅡ・芝1400mを照合。[復元表](verified-card.json)に保存。取得した本文gzipと時刻・SHA256は[source-requests.json](source-requests.json)。保存済みJRA公式完全履歴でも16頭の同日・京都芝1400・本人着順が結果表と一致し、JRAへの追加HTTPなしで裏付けた。[公式資料の対照](cached-official-crosscheck.json)。

## 保存と保護

Firestoreの `raceDays/day-2024-12-21` だけを1回読み取り、変更前バックアップ[before.json.gz](before.json.gz)を保存。[計画](plan.json)を検証後、取得時のupdateTimeを前提条件として1件だけ条件付き保存。[成功応答](commit.json)を受領。エラー・リトライ0。無料枠残量の測定ではない。

変更は京都11Rの18頭の馬名・枠番とクラスGⅡ。元のチェック状態やnotionId、別レース、馬の回顧評価、予想スナップショットは保持。Firestoreの値型も含めて他レースのフィールド不変を確認。archiveUpdatedAtは保存時にサーバー時刻で更新。

保存応答を使い、DB再取得や全件エクスポートなしで公開ZIP・2024年12月のraceDaysチャンク・index.htmlの当該初期データ・既存同期ベースラインへ反映。新しい名前は16番ナムラクレア等を含む18頭。旧チャンクは既存世代のため保持。月別チャンクの全参照ファイルのバイト数とSHA256、ZIPのCRCを検証。

ZIP全体の取得時刻や各コレクションの読取カーソルは進めず、対象日の `_publicSnapshotAt` だけを保存時刻に設定。次回の差分同期を飛ばさず、今回のファイル更新を理由に全件取得へ切り替わらないよう、同期状態のZIPハッシュ・世代・当日のデータを整合させた。一般/管理画面の既存の公開キャッシュ更新処理で、公開版より古い端末データへ反映される。公開版より新しいローカル編集は従来どおり保護する。

## 検証・再現

[validation.json](validation.json)と[publication-validation.json](publication-validation.json)。18頭がDB成功計画・ZIP・月別JSON・初期データ・同期状態で一致。別日・別レース・全馬の回顧は不変。キャッシュ更新の既存回帰テスト7件成功（[記録](cache-tests.log)）。

```sh
python maintenance/racecard-repair/20241221-hanshin-c/verify.py
node --test tests/public-cache-refresh.test.mjs
```

`repair.mjs` は通常実行ではDBへ接続しない。既に保存済みなので `--apply` を再実行しない。再実行防止とupdateTime条件を備える。`publish.py` は保存応答によるオフライン公開再構築用で、Firestoreには接続しない。修正の前提コミットは[baseline.json](baseline.json)に固定。
