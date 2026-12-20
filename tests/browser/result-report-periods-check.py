import pathlib,json
from playwright.sync_api import sync_playwright
root=pathlib.Path('.');out=root/'.local/report-period-check';out.mkdir(exist_ok=True)
with sync_playwright() as p:
 browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True)
 for width in [390,1180]:
  page=browser.new_page(viewport={'width':width,'height':900});page.route('**/*',lambda route:route.abort());errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.set_content('<html><body style="background:#151823;color:white"><section id="weeklySavedResults"></section></body></html>')
  css=pathlib.Path('race-review-tools.css')
  if css.exists():page.add_style_tag(content=css.read_text())
  page.evaluate('''() => {Object.assign(window,{isEditMode:true,currentView:'week',selectedDate:null,raceDays:['2025/12/31','2026/1/3','2026/2/1'].map((date,i)=>({id:'d'+i,date,venues:[]})),escHtml:v=>String(v),horseRaceRefreshEventBadges(){},renderWeek(){},renderWeekContent(){},getThisWeekDates:()=>['2026/1/3','2026/1/4'],dateToNum:d=>Number(d.replaceAll('/','')),ensureRaceId:()=>'',waitForFirebase:async()=>true,showToast(){},SharedPredictionRuntime:{goingFor:()=> '良'},DataArchive:{read:async()=>[],invalidate(){}}});}''')
  for f in ['betting-results-model.js','weekly-review-model.js','weekly-publication-model.js','weekly-report-visuals.js','race-review-tools.js']:page.add_script_tag(content=pathlib.Path(f).read_text())
  page.evaluate('refreshWeeklyPredictionResults()');page.get_by_label('集計期間',exact=True).wait_for();page.get_by_label('集計期間',exact=True).select_option('month');page.get_by_label('対象月',exact=True).select_option('2026-01');assert page.get_by_label('対象月',exact=True).input_value()=='2026-01';page.get_by_label('集計期間',exact=True).select_option('all');page.wait_for_function("document.querySelector('#weeklySavedResults').textContent.includes('全期間の予想結果')");assert page.locator('[onclick="publishWeeklyResultCard(this)"]').count()==0;page.screenshot(path=str(out/f'{width}.png'));assert not errors,errors;page.close()
 browser.close()
print('Mobile390 and desktop1180: week/month/all controls passed; external requests blocked; DB0')
