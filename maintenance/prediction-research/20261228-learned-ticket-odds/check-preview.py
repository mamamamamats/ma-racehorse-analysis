import pathlib,json,math
from playwright.sync_api import sync_playwright
P=pathlib.Path(__file__).resolve().parent;params=json.loads((P/'model-parameters.json').read_text());v=P/'browser-validation.json'
with sync_playwright() as p:
 browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox']);page=browser.new_page(viewport={'width':1200,'height':900});errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.route('**/*',lambda route:route.continue_() if route.request.url.startswith('file:') else route.abort());page.set_content((P/'preview.html').read_text(),wait_until='load');assert page.locator('tbody tr').count()==8;a=page.evaluate('researchCalculate()');assert a['total']==0
 for target,price,amount in [('win1',5,200),('wide12',15,400),('wide13',12,400)]:
  row=page.locator('tr[data-target="'+target+'"]');row.locator('.odds').fill(str(price));row.locator('.amount').fill(str(amount))
 r=page.evaluate('researchCalculate()');assert r['total']==1000 and not r['missing'];expected=200*5*r['probabilities']['win1']+400*15*r['probabilities']['wide12']+400*12*r['probabilities']['wide13'];assert abs(r['paid']-expected)<1e-9;assert '購入推奨は出しません' in page.locator('#gate').inner_text()
 x={'topScore':6,'gap12':1,'gap23':.4134920634920638,'fieldSize':16,'coverage':.9090909090909091,'scoreGapInteraction':6,'gapSquared':1,'engine':'shared-six-race-level-v3'}
 for target,m in [(k.split('|')[1],m) for k,m in params.items() if k.startswith('saved_actual|')]:
  z=m['intercept']+sum((x[n]-m['means'][i])/m['scales'][i]*m['coefficients'][i] for i,n in enumerate(m['numericFeatures']))+sum(float(x['engine']==e)*m['coefficients'][len(m['numericFeatures'])+i] for i,e in enumerate(m['engineCategories']));prob=1/(1+math.exp(-z));assert abs(r['probabilities'][target]-prob)<1e-10
 page.locator('tr[data-target="wide12"] .odds').fill('');assert page.evaluate('researchCalculate()')['missing'];page.locator('#coverage').fill('60');assert '80%未満' in page.locator('#warnings').inner_text();page.set_viewport_size({'width':390,'height':844});assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1');assert not errors
 page.locator('#field').fill('0');assert page.evaluate('researchCalculate()')['invalid']
 browser.close();v.write_text(json.dumps({'passed':True,'targetsRendered':8,'serializedProbabilitiesMatch':True,'multiTicketAmountAndExpectationMatch':True,'missingOddsBlocksPortfolioCalculation':True,'researchGateAlwaysRetained':True,'coverageWarning':True,'mobilePageNoOverflow':True,'externalRequestsAllowed':False,'dbReads':0,'dbWrites':0},indent=2)+'\n');print(v.read_text())
