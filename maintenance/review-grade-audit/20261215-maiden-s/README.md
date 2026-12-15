# 未勝利戦のS評価：見直し候補抽出

ユーザー方針：未勝利戦のSは原則付けない。全体でもSは例外的な評価とし、具体的な強さの根拠を確認する。年内の採点式・重みは変更しない。

公開ZIPだけを読み、未勝利と書かれたSを全件抽出。**評価変更案の確定やDB反映は行っていない。** 未勝利という理由だけで一律Bにはせず、A/B/C/Fの適切な評価を本文・条件・具体的根拠から確認する。過去の据置・承認は記録を残し、新たな承認まで変更しない。

- 抽出：1,320回顧／1,320候補ID・1,226頭
- 分類確認：1件（例：2勝未勝利、紐付け先クラスとの矛盾）
- 同じ原文等の重複グループ：0件。配列順で自動更新しない。
- 過去判断の記録あり：0候補。以前の指示を参照。
- DB読み取り0・書き込み0、評価・公開JSON・採点式変更0。

## 確認の順番

下記は文字列一致による整理。否定・複合的文脈や実際の時計を判定するものではなく、有利条件の記述があっても強い馬を機械的に下げない。具体的な走破時計・ラップの数値自体はこの整理で強さ判定していない。

|区分|候補数|
|---|---|
|有利条件・時計の記述あり|603|
|有利条件と強さの記述が混在|21|
|原文の個別確認|614|
|不利・時計・ラップ等の記述あり|81|
|分類確認|1|

## 原文付き一覧

全候補は[CSV](candidates.csv)／[JSON](candidates.json)。各Markdownも提案欄・理由の材料・回顧原文全文を同じ行に掲載。提案欄は未判定。

- [candidates-01.md：100件](candidates-01.md)
- [candidates-02.md：100件](candidates-02.md)
- [candidates-03.md：100件](candidates-03.md)
- [candidates-04.md：100件](candidates-04.md)
- [candidates-05.md：100件](candidates-05.md)
- [candidates-06.md：100件](candidates-06.md)
- [candidates-07.md：100件](candidates-07.md)
- [candidates-08.md：100件](candidates-08.md)
- [candidates-09.md：100件](candidates-09.md)
- [candidates-10.md：100件](candidates-10.md)
- [candidates-11.md：100件](candidates-11.md)
- [candidates-12.md：100件](candidates-12.md)
- [candidates-13.md：100件](candidates-13.md)
- [candidates-14.md：20件](candidates-14.md)

## 次の判断

展開が向いた・時計が速くない等を確認する群から、本文を個別に読んで変更案を作り、ユーザー承認後のみ保存する。例外的Sの維持にも客観的時計・ラップ・不利克服等を確認し、根拠が曖昧ならS据置の自動承認とはしない。分類や対象レースに矛盾があれば先に保留する。

抽出は `python maintenance/review-grade-audit/20261215-maiden-s/extract.py` で再現。元ZIPが更新された場合、過去ファイルを上書きせず新しい日付ディレクトリに保存する。
