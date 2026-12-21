from pathlib import Path
import json,collections,datetime,hashlib
P=Path(__file__).parent;load=lambda n:json.loads((P/n).read_text());r=load('results.json');d=load('dataset.json');c=load('comparison.json');f=load('previous-frozen-weekend.json');s=load('source-provenance.json')
fmt=lambda v:'—' if v is None else f'{v:.1f}'
def metricsrow(label,m):return f"|{label}|{m['wins']}/{m['races']}（{fmt(m['winRate']*100)}%）|{m['places']}/{m['races']}（{fmt(m['placeRate']*100)}%）|{fmt(m['winROI']['percent'])}%|{fmt(m['placeROI']['percent'])}%|"
def table(rows):return '|方式|勝率|3着内率|単勝回収率|複勝回収率|\n|---|---|---|---|---|\n'+'\n'.join(metricsrow(k,v) for k,v in rows)
week=r['metrics']['weekend'];cum=r['metrics']['outOfTimeCumulative'];names={'overall':'総合評価','venue_factor':'競馬場適性','distance_factor':'距離適性','going_factor':'馬場適性','form':'調子指数','lap':'ラップ適性'}
coeff='|要素|前回の直近係数|今回の直近係数|差|除外時の好走率低下|\n|---|---|---|---|---|\n'+'\n'.join(f"|{names[k]}|{v['previousLatest']:.3f}|{v['currentLatest']:.3f}|{v['change']:+.3f}|{v['currentRemovedLossPP']:+.2f}pt|" for k,v in c['factorCoefficientChanges'].items())
weights='|案|総合/場/距離/馬場/調子/ラップ|適性加点倍率|今週好走|今週 単勝/複勝回収率|累積好走|累積 単勝/複勝回収率|\n|---|---|---|---|---|---|---|\n'
for t in load('plan.json')['weightTrials']:
 k='weight_'+t['id'];a,b=week[k],cum[k];weights+=f"|{t['id']}|{'/'.join(str(t['weights'][x]) for x in ['overall','venue','distance','condition','form','lap'])}|{t['bonusScale']}|{a['places']}/{a['races']}|{a['winROI']['percent']:.1f}% / {a['placeROI']['percent']:.1f}%|{b['places']}/{b['races']}|{b['winROI']['percent']:.1f}% / {b['placeROI']['percent']:.1f}%|\n"
old=c['sameRaceComparison']['score'];newrows=[('固定標準（重み全3）',week['score']),('前週の適性加点半分案',week['weight_bonus_half']),('前週固定6要素モデル',f['models']['previous_spec_lr']),('前週固定・件数条件付きモデル',f['models']['full_counts_lr']),('前週固定・休養等追加モデル',f['models']['extended_lr'])]
text=f'''# 2026/12/21 週次集計・継続研究

**年内は集計を継続し、アプリの採点・重みを変更しない。** 直近12/19–20の24Rで、固定標準と前週候補の適性加点半分はともに10好走。複勝回収率は標準92.5%、半分85.4%で、直近週末に改善は確認できない。

## 追加対象と鮮度

今回の追加は43R。12/19の13R＋12/20の11Rが新週末24R、前回欠けた12/13の18Rを補完し、過去評価の修正で10/31の1Rが80%採点カバー基準を新たに満たした。旧131Rを削除せず重複排除して174R・2,244頭。期間は2026/10/4–12/20。学習専用39R、開催日ごとの時系列テスト135R。旧157/121や前回93を最新対象数として流用しない。[対象raceId・除外](dataset.json)、[追加/共通台帳](comparison.json)、[テスト日と学習数](results.json)。

|日付|出馬表|保存予想文書|結果文書|全体回顧|遡及検証対象|
|---|---|---|---|---|---|
'''
for day,counts in s['weekend'].items():text+='|'+ '|'.join(map(str,[day,counts['cards'],counts['predictionDocuments'],counts['resultDocuments'],counts['wholeReviews'],counts['eligibleRetrospectiveRaces']]))+'|\n'
text+=f'''
ZIP更新 {s['zipExportedAt']}、prediction-data更新 {s['archiveExportedAt']}。開催日は鮮度を比較して選び、raceIdで結合。承認後に保存された修正済み公開評価を使用し、未承認の評価候補95件を特徴量へ上書きしない。ソース間の出馬表不一致{len(s['daySourcesDisagree'])}日、raceIdの内容矛盾{len(s['cardIdentityConflicts'])}件。[ファイル版とSHA256](source-provenance.json)。新週末70R中、クラス対象外32R、採点可能馬80%未満14Rを除外。累積除外356R＝クラス213＋採点不足142＋結果不整合1。

開催日・コース・本人着順を保存済み完全公式履歴で支持できた累積対象は90/174R。直近週末24Rは取得済み完全履歴が古く独立支持0Rであり、公開出馬表/結果の同日raceId整合を使った暫定集計。完全な公式確認済みとは称さず、日付を別年へ自動補正しない。日付不明30,610回顧・紐付け矛盾25回顧を特徴量から除外。

## 直近週末だけ：前週モデルは再学習せず評価

現在の修正済み回顧を用い、対象日より前の走だけから特徴量を作成。前週に保存された3推定器を読み込み、そのまま24Rを予測した。前週モデルは保存時点で2026/12/6まで学習したもの。12/19–20の結果は学習していない。[固定モデル評価](previous-frozen-weekend.json)。同一24Rで各方式の最高点1頭を選び、単複各100円、確定払戻を用いる。24Rの配当は各方式とも24R分あり、オッズの推定回収率ではない。

'''+table(newrows)+'''

前週固定の拡張モデルは11/24好走・複勝109.2%だが、標準より好走が1頭多いだけで改善確定ではない。標準の好走率95% Wilson区間は24.5–61.2%。開催日が2日だけのため、日単位ブートストラップ区間は推定しない。

同じ週末を日付順に更新学習した別集計は、6要素9/24、件数条件8/24、拡張8/24。[results.json/metrics/weekend](results.json)。12/20の学習には12/19を含むため、前週固定モデルの結果と混同しない。

## 保存済み標準予想の集計（遡及24Rとは別）

12/19–20は保存予想38R中、本命取消1Rを除く37R。勝利6/37（16.2%）、3着内18/37（48.6%）、単勝59.5%・複勝100.8%。**登録時刻は12/19 18:31、12/20 18:48日本時間の当日夜で、発走前に保存された予想の実績として扱わない。** 現在のコードは日付だけで `same-day-preoff-unverified` と分類するため、時刻を併記して誤解を避ける。

補完後の前週12/12–13は40R・10勝20好走（50.0%）、単勝84.0%・複勝85.3%。今回との差は好走率−1.35pt・複勝+15.56ptだが、前週40Rには翌日以降登録9Rを含み、対象レース・登録時点が異なる。モデル性能改善の証拠ではない。発走前時刻を確認できる保存予想群の検証は未完。[保存日時・取消・配当の台帳](saved-snapshots.json)。

## 累積と前回比を分解

'''+table([('固定標準',cum['score']),('適性加点半分',cum['weight_bonus_half']),('6要素を各日より前で学習',cum['previous_spec_lr']),('件数条件も学習',cum['full_counts_lr']),('休養等も学習',cum['extended_lr'])])+f'''

累積135Rは学習量の異なる各日のテストを足した参考値であり、単一の最終モデルの性能ではない。直近週末の表と分けて扱う。

同じ前回テスト93R・同じ結果の固定標準に限ると、前回29/93（31.2%）→今回の修正済み回顧では33/93（35.5%）、+4.30pt。単勝69.0→59.2%、複勝63.5→69.0%。これは回顧評価修正・データ鮮度の影響で、採点式を改善した結果ではない。その共通93Rへ、補完と新週末42Rを加えた結果が53/135（39.3%）。追加集団と同一対象の変化を混ぜない。

累積標準の複勝払戻13,550円のうち、12/13中山8Rリアルショットの3,480円が25.7%を占める。累積100.4%は高配当1件への依存が大きい。[配当集中・共通93Rの全方式比較](comparison.json)。6要素学習と標準の累積好走率差は−2.96pt、日単位95%区間−10.37〜+5.92ptで優劣不明。

## パラメータ案の観測

'''+weights+'''
アプリの重みは全3のまま、適性加点倍率・レース加点倍率も未変更。前回の「加点半分」は今回週末で好走増がなく複勝回収率が下がったため採用しない。総合6案は11/24好走だが探索結果であり、この週末を見て最適重みと決めない。年末まで収集を優先する。

## 各要素の寄与度と変化

'''+coeff+'''

標準化ロジスティック係数。前回は12/12直前、今回は12/20直前の学習値で、学習集合と回顧が変わっている。アプリの整数重みとは別。除外効果は同じ135R上で直接の要素列だけ外して再学習した差で、派生する適性加点は残る。負の低下＝除いた方が良かったという探索結果。因果効果でも、単純に重みを下げるべきという意味でもない。今回も要素を足せば安定して良くなる根拠は弱い。

## 新要素と条件別・不足

- 休み明けは3暦月/6暦月。実際の前走日を確認できたのは664/2,244頭（29.6%）。最後に回顧した日を前走日で代用しない。拡張モデルで休養要素を加えた累積差は+2好走、直近週末は差0。
- 脚質の数値位置取りは30.0%、想定ペース材料は75.4%。脚質×ペースを加えた累積差+1好走、直近週末は差0。条件替わり追加は累積−4好走、週末差0。
- 芝64R・ダート71Rの時系列テストを分離。初期学習は芝24R・ダート15R。距離帯→競馬場・正確な距離の区分で、初期学習40Rかつテスト20Rの事前基準を満たす区分は0。条件専用の重みは提案しない。
- 評価件数別・ラップ件数別の好走率はresults.json/sampleCountAssociation。データ量との関連であり、件数を増やした因果効果ではない。
- 公開diagnosisReviewは11件。研究候補は別ファイルに承認IDを付ける。敗因メモは事後分析のみで予想特徴量には使わない。

## 次回と再現

[plan.json](plan.json)の閾値・8重み案・除外定義を維持。[fitted-models-for-next-week.json](fitted-models-for-next-week.json)に12/20までの174Rから学習した3モデルを次週用として保存した。アプリに組み込んでいない。次回はこれを固定したまま次の未使用土日を評価し、新規追加と過去評価修正を別々に集計する。今回週末を再度未使用テストと呼ばない。

```sh
node maintenance/prediction-research/20261221/build-dataset.cjs
python maintenance/prediction-research/20261221/run-study.py
python maintenance/prediction-research/20261221/compare-weeks.py
python maintenance/prediction-research/20261221/validate-study.py
```

今回の入力バージョンを変えると同じ数値にはならないため、source-provenance.jsonのコミットとハッシュを優先する。前回ファイルは変更しない。研究ファイルのみ保存。DB接続/読み取り/書き込み0件、課金・運用変更0件。
'''
(P/'README.md').write_text(text)
(P/'hypotheses.json').write_text(json.dumps({'candidates':[{'id':'PR-20261221-001','hypothesis':'適性加点半分の改善が未使用週末でも続くか','result':'今回10/24で標準と同数、複勝85.4<92.5','status':'collect-only-not-adopted'},{'id':'PR-20261221-002','hypothesis':'前週固定の拡張モデルに再現性があるか','result':'11/24・複勝109.2。少数かつ再学習版は8/24で不安定','status':'collect-only-no-production-change'},{'id':'PR-20261221-003','hypothesis':'高配当依存を増やさず回収率が改善するか','result':'累積複勝払戻の25.7%が1件に集中','status':'collect-more-unseen-weekends'}],'approvalRequiredBeforeProductionChange':True},ensure_ascii=False,indent=2)+'\n')
