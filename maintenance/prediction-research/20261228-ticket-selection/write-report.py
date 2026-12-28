import pathlib,json,gzip,math
import numpy as np,pandas as pd
P=pathlib.Path(__file__).resolve().parent;read=lambda n:json.loads((P/n).read_text() if (P/n).exists() else gzip.decompress((P/(n+'.gz')).read_bytes()));m=read('metrics.json');base='common_baseline';trial='Lunknown50_Fhistorical10_raw_Rnone';t=read('threshold-grid.json');changes=read('changes-vs-baseline.json');d=pd.DataFrame(json.loads(gzip.decompress((P/'ticket-ledger.json.gz').read_bytes())))
names={'win_top1':'単勝1位','place_top1':'複勝1位','wide_12':'ワイド1―2位（1点）','wide_1to23':'ワイド1→2・3位（2点）','wide_1to234':'ワイド1→2・3・4位（3点）','wide_box123':'ワイド上位3頭BOX（3点）','quinella_12':'馬連1―2位（1点）','quinella_1to23':'馬連1→2・3位（2点）','quinella_1to234':'馬連1→2・3・4位（3点）','quinella_box123':'馬連上位3頭BOX（3点）','trio_123':'三連複1―2―3位（1点）','trio_two_axis_12to345':'三連複1・2位軸→3・4・5位（3点）','trio_one_axis_1to2345':'三連複1位軸→2〜5位（6点）','trio_formation_1_23_2345':'三連複1位―2・3位―2〜5位（5点）','trio_box1234':'三連複上位4頭BOX（4点）','trio_box12345':'三連複上位5頭BOX（10点）'}
def metric(per,mo,s):return next(x for x in m if x['period']==per and x['model']==mo and x['strategy']==s)
def f(x):return '—' if x is None else f'{x:.2f}%'
def table(period):
 s='|買い方|配当確認R|基準|50件不明＋枠|\n|---|---:|---:|---:|\n'
 for k,n in names.items():
  a=metric(period,base,k);b=metric(period,trial,k);s+=f'|{n}|{a["settledRaces"]}|{f(a["ROI"])}|{f(b["ROI"])}|\n'
 return s
text='''# ワイド・馬連・三連複の回収率と、点数・点差による券種提案の検証

**結論：単複で良かった50件不明＋枠補正は、ワイド・馬連の1―2位買いでは悪化した。券種ごとの別評価が必要。「6点以上かつ2位に1点差なら単勝」のような点数だけの自動切替は、今回の全件では利益化していない。まず買い方候補と根拠・見送りを表示し、事前オッズを加えて判断する設計が合理的。**

## 対象と精算

前回の複合分析を変えず、298実レース・3,637評価馬を全件再利用。10/4〜12/27の保存予想414文書からの重複排除・対象選択も前回のまま。確定配当252R、旧custom46Rの配当なしは損失0とせず除外。27補正案＋保存元＋共通基準の29方式、16買い方を比較。ユーザー指示どおり訓練/テストの分割なし、前回補正の再推定なし。全件探索であり将来の最適性を検証した結果ではない。

1点100円。回収率=確定払戻合計÷（購入額−返還額）。多点買いで投資額も増えるため、同額投資の収益額比較ではない。同一組合せを重複購入しない。取消/全返還/特払は既存betting-results-model.jsと一致させた。データにないオッズを推測していない。

以下の「1位、2位」は各方式の**試算スコア順**。保存時の印◎○▲とは異なる場合がある。保存スコア元◎と共通再構成基準◎の差は前回説明どおり1R。買い目を結果に合わせて選んでいない。

## 全期間：252Rの確定払戻

'''+table('all')+'''
5頭必要な買い方は、評価馬が3/4頭しかない3Rを除き249R。4頭必要なら1R除き251R。対象数差を隠さず表示した。原則同じスコア方式・同じ必要頭数なら同一レースで比較。

ワイド1→2・3位は75.62%→58.06%、的中救済2R・喪失9R、純利益差−8,850円。馬連1―2位は90.83%→63.10%、救済1R・喪失3R、純利益差−6,990円。逆に馬連1→2〜4位では66.97%→80.04%と改善した。単複で選択が改善したことと、相手選択まで改善したことは別。

## 現方式v3の101Rだけ

'''+table('v3')+'''
前回の全件単複比較では50件不明＋枠が有力だったが、連系の1―2位は現方式でも悪化。単勝向け/複勝向け/連系向けの評価目的を一緒にしない。

全27案から同じ101Rで高かったのは「比較Nを変えず、条件別枠の市場期待補正だけ」のワイド1→2・3位106.19%（最大払戻1Rを除くと95.85%）。同じ全件で最良案を探した数字で、今後の推奨モデルとして自動採用しない。

### 実際の保存印による既存フォーメーション

既存設定を再利用：単複◎、2連は◎→○▲☆、三連複は◎―○▲―○▲△☆。☆は保存版の条件付き生成だけを使い、旧自動5位☆を勝手に足していない。

|期間|ワイド|馬連|三連複|
|---|---:|---:|---:|
|全252R|75.86%|77.83%|47.61%|
|現v3・101R|90.74%|100.42%|44.08%|
|12/26・27・24R|74.55%|121.95%|0.00%|

現方式の2連は309点・30,900円、三連複719点・71,900円。スコア上位固定点数の表とは買い方が異なる。実際のユーザー購入履歴や資金配分の損益ではない。

## 「何点、何点差なら何を買うか」

上位スコア[5,6,7]と1―2位差[0.5,1,2]の固定4×4区分を採点方式別に作成。加えて、事前宣言した最小スコア6種類×1―2位差7種類×2―3位差3種類を比較し、2スコア方式×3対象範囲×16買い方の**12,096条件**を全保存。結果が良い条件だけ切り出して推奨しない。固定セルは現方式101Rを16分割するため多くが少数。

|条件と方式|配当確認R|単勝1位|ワイド1→2・3位|馬連1―2位|
|---|---:|---:|---:|---:|
|基準・全件：1位6点以上・1点差以上|51|62.75%|89.02%|157.06%|
|基準・v3：1位6点以上・1点差以上|25|77.20%|125.60%|320.40%|
|基準・v3：1―2位差1点以上|36|84.72%|166.25%|222.50%|
|50件不明＋枠・v3：1―2位差1点以上|35|57.71%|64.43%|0.00%|

**有望な追加確認候補**：基準スコアの現方式v3で「1位が2位に1点以上離す→ワイド1→2・3位2点」は36R・166.25%、最大払戻1Rを除いて138.43%。ただし全方式混合の同条件86Rは93.26%。評価馬が出走頭数の80%以上の条件も付けると現方式28R・152.50%へ母数減少。現方式の限定的な探索仮説であり、確定ルールにできない。先の50件不明＋枠スコアへ同じ1点差ルールを転用すると64.43%なので**どのスコアを使うかを固定する必要がある**。

馬連1―2位のv3基準107.03%は最大1Rを除くと37.10%。点差条件で高く見える馬連も高配当依存が強い。「高スコア・大差なら単勝が最適」という単純な関係は確認できなかった。

参考として、評価頭数80%以上・1位5点以上を入口に、6点以上1点差なら単勝、上位2頭拮抗かつ3位を離せば馬連、他の軸ありならワイド、上位3頭拮抗かつ4位を離せば三連複、それ以外見送り、という直観的な固定分岐も試算。基準で全件55.70%、現方式87.72%。補正後で全件40.92%、現方式61.56%。**この試作分岐は採用しない。** 分岐を作るだけで回収率が上がるわけではない。分岐別の回収率を見てから規則を捏造せず、不成立の試作も保存した。

## 三連複を買うなら

全期間の1・2位2頭軸→3・4・5位3点は181.49%と見えるが、11/15東京12Rの102,630円が払戻の75.70%を占め、それを除くと44.27%。現方式101Rでは32.18%。古い方式の一撃を現在の最適買い方と扱わない。

現方式・今回比較した買い方では、1位1頭軸→2〜5位6点が基準/50件不明＋枠とも55.30%。上位5頭BOX10点は基準37.60%、補正46.73%。この範囲では6点軸流しのほうが良いが、黒字の根拠ではない。1・2位両方が必要な2頭軸は軸2頭の取りこぼしが大きい。三連複は現時点で積極推奨せず、相手の3着内確率とオッズを確認して条件が合う場合だけ候補にする。

## 馬券提案機能の合理的な設計

1. **評価の信頼性を先に表示**：採点方式・スコア欠損・採点対象頭数/出走頭数・各馬の回顧母数・レース加点の比較母数を表示。不明と低評価を混同しない。評価頭数不足なら自動で強い推奨を出さない。
2. **単勝/馬連/ワイド/三連複を別目的で推定**：単勝は1着確率、馬連は上位2頭に入る同時確率、ワイドは指定2頭がともに3着内の確率、三連複は指定3頭が上位3頭を占める確率。各馬の単勝確率や3着内率を独立として掛けない。単複で良いスコアを無条件で連系に流用しない。
3. **点数・点差は説明と候補絞り込みに使う**：単勝は1位―2位差、馬連2頭軸は2位―3位差も見る。ワイドは軸の3着内の安定性と相手、三連複は3〜5位の集中度・評価対象頭数を見る。スコア6点自体は60%の確率ではない。
4. **事前オッズで期待払戻を確認**：単勝/馬連/ワイド/三連複それぞれの組合せオッズをレース前時点で保存。ワイドの幅は下限を保守的に使用。1点なら `的中確率×オッズ > 1`、m点均等買いなら `Σ(各組合せの的中確率×オッズ)/m > 1` を最低条件にする。三連複が互いに排他的でも、ワイドで複数組的中しても期待値の和は成立する。点数を増やすほど必要な払戻も増える。
5. **見送りと根拠を出す**：同じ採点版・条件での件数、的中率、回収率、最大払戻を除いた回収率、不確実性を併記。期待値が不明/不足なら「買い方候補」止まり。事前の馬連・ワイド・三連複オッズがない現在、結果の確定配当を事前オッズとして代用しない。

今回の成果は研究ファイルのみ。アプリ画面/採点/保存済み予想/DBは変更していない。アプリへ入れるなら「◎7.1点・2位との差1.2点：単勝確定」より「ワイド2点が検証候補、該当36R、事前オッズ未確認、期待値未判定」のように段階表示する。過去30R/50Rは仮の最低表示基準であり、サンプルが多ければ将来利益が保証されるものでもない。

## 保存物・再実行

- `node build.cjs`：公開manifestのハッシュを確認し、前回29方式のスコアをそのまま再利用。全買い目・精算をticket-ledger.json.gzへ保存。
- `python analyze.py`：全16買い方、採点版別/点差別、閾値全探索、試作分岐、探索的レースbootstrapを生成。
- `node validate.cjs`：既存アプリの精算モデルとの独立照合8,034件、前回単複指標232件の再現一致、公開ファイル不変を検証。
- [全期間・現方式比較図](ticket-roi.png)、[全方式・全券種指標](metrics.json.gz)、[全閾値探索](threshold-grid.json.gz)、[固定点数/点差区分](score-gap-bands.json.gz)、[閾値候補一覧](exploratory-threshold-leaders.json)、[保存印フォーメーション](actual-saved-formation-metrics.json)、[不採用の固定分岐](illustrative-policy.json)、[再現検証](validation.json)。
- bootstrapは同一レース単位・2,000回の探索用95%区間。閾値選択の多重性や、前回休養係数を同じ全件で推定した影響を補正していない。推奨の保証区間ではない。

Firestore接続/読み取り/書き込み0件。課金・本番変更0件。
'''
(P/'README.md').write_text(text)
# Save the specific candidate with support and leave-largest-return evidence, explicitly not an approved rule.
g=d[(d.model==base)&(d.currentV3==True)&(d.gap12>=1)&(d.strategy=='wide_1to23')&(d.known==True)];rng=np.random.default_rng(190);idx=rng.integers(len(g),size=(5000,len(g)));v=100*g.payout.to_numpy()[idx].sum(axis=1)/g.net.to_numpy()[idx].sum(axis=1);(P/'candidate-wide-rule.json').write_text(json.dumps(dict(status='research-hypothesis-not-approved-for-production',model=base,engine='shared-six-race-level-v3',condition='gap12>=1',strategy='wide_1to23',races=len(g),ROI=100*g.payout.sum()/g.net.sum(),returnYen=int(g.payout.sum()),netYen=int(g.net.sum()),exploratory95Percentile=[np.quantile(v,.025),np.quantile(v,.975)],noIndependentValidation=True,missingPreRaceOdds=True),ensure_ascii=False,indent=2)+'\n')
# Standalone scientific figure: labels English to avoid depending on system CJK fonts.
import os;os.environ.setdefault("MPLCONFIGDIR","/tmp/ma-racehorse-mpl");import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
keys=['win_top1','place_top1','wide_1to23','quinella_12','quinella_1to234','trio_two_axis_12to345','trio_one_axis_1to2345'];labels=['Win #1','Place #1','Wide 1-2/3','Quinella 1-2','Quinella 1-2/3/4','Trio 1+2 -> 3/4/5','Trio 1 -> 2/3/4/5'];fig,axs=plt.subplots(1,2,figsize=(13,5),sharey=True)
for ax,period,title in zip(axs,['all','v3'],['All settled forecasts (249-252 races)','Current v3 (101 races)']):
 y=np.arange(len(keys));a=[metric(period,base,k)['ROI'] for k in keys];b=[metric(period,trial,k)['ROI'] for k in keys];ax.barh(y-.18,a,.36,label='Common baseline',color='#426b9c');ax.barh(y+.18,b,.36,label='Unknown N<50 + frames',color='#d59132');ax.axvline(100,color='#444',linestyle='--',linewidth=1);ax.set_yticks(y,labels);ax.invert_yaxis();ax.set_xlabel('Return / effective stake (%)');ax.set_title(title);ax.grid(axis='x',alpha=.15)
 for yy,aa,bb in zip(y,a,b):ax.text(aa+1,yy-.18,f'{aa:.1f}',va='center',fontsize=8);ax.text(bb+1,yy+.18,f'{bb:.1f}',va='center',fontsize=8)
axs[0].legend(loc='lower right',fontsize=8);fig.suptitle('Ticket-specific evaluation: win/place improvements do not transfer to pairs',fontsize=12);fig.tight_layout();fig.savefig(P/'ticket-roi.png',dpi=150);plt.close(fig)
print('Report and figure written')
