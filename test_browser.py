"""Optional browser smoke tests; install playwright and Chromium separately."""
import os, subprocess, sys, time, urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
ROOT=Path(__file__).resolve().parent
url='http://127.0.0.1:8765'
p=subprocess.Popen([sys.executable,'-m','uvicorn','app:app','--host','127.0.0.1','--port','8765','--no-access-log'],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
try:
    for _ in range(100):
        try:
            with urllib.request.urlopen(url+'/api/v1/health',timeout=1) as response:
                if response.status==200:break
        except OSError:time.sleep(.1)
    else:raise RuntimeError('Backend failed to start')
    with sync_playwright() as pw:
        opts={'headless':True}
        if os.getenv('CHROMIUM_PATH'):opts['executable_path']=os.environ['CHROMIUM_PATH']
        browser=pw.chromium.launch(**opts)
        page=browser.new_page(viewport={'width':1360,'height':900})
        errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto(url);expect(page.get_by_text('Engine ready · 24 pathways')).to_be_visible()
        if os.getenv('KINPATH_SCREENSHOTS'):page.screenshot(path=str(ROOT.parent/'Kinpath_Web_Setup.png'),full_page=True)
        page.get_by_role('button',name='Load fictional family').click()
        expect(page.get_by_text('20 responses')).to_be_visible()
        expect(page.get_by_role('button',name='Generate counsellor report')).to_be_enabled()
        page.get_by_role('button',name='Generate counsellor report').click()
        expect(page.get_by_role('heading',name='Provisional shortlist')).to_be_visible()
        expect(page.locator('.candidate-head .score')).to_have_text(['82.91%','79.73%','78.52%'])
        expect(page.get_by_role('link',name='View source').first).to_be_visible()
        expect(page.get_by_role('heading',name='Common Ground · career comparison')).to_be_visible()
        expect(page.get_by_role('heading',name='Family gap map')).to_be_visible()
        expect(page.get_by_role('button',name='Print / Save as PDF')).to_be_visible()
        page.get_by_label('Filter gap chart by caregiver').select_option('mother')
        expect(page.get_by_role('progressbar',name='aligned count')).to_be_visible()
        page.get_by_label('Filter gap chart by caregiver').select_option('all')
        if os.getenv('KINPATH_SCREENSHOTS'):page.screenshot(path=str(ROOT.parent/'Kinpath_Web_Report.png'),full_page=True)
        page.get_by_role('button',name='Return to review').click()
        page.get_by_role('button',name='02 · Student').click()
        expect(page.get_by_role('heading',name='The student perspective')).to_be_visible()
        page.get_by_role('radio').first.check()
        page.get_by_role('button',name='Skip / clear answer').first.click()
        expect(page.get_by_role('button',name='02 · Student')).to_contain_text('19/20')
        page.get_by_role('button',name='Reset session').click()
        expect(page.get_by_role('heading',name='Start a fictional family session')).to_be_visible()
        expect(page.get_by_role('button',name='02 · Student')).to_contain_text('0/20')
        expect(page.get_by_role('checkbox',name='I confirm',exact=False)).not_to_be_checked()
        for scenario, expected in [('career_shift','81.36%'),('single_caregiver','88.67%'),('limited_budget','77.41%'),('wellbeing',None)]:
            page.get_by_label('Demo scenario').select_option(scenario)
            page.get_by_role('button',name='Load fictional family').click()
            page.get_by_role('button',name='Generate counsellor report').click()
            if expected:
                expect(page.get_by_role('heading',name='Provisional shortlist')).to_be_visible()
                expect(page.locator('.candidate-head .score').first).to_have_text(expected)
            else:
                expect(page.get_by_role('heading',name='Human review required')).to_be_visible()
                expect(page.locator('.candidate')).to_have_count(0)
            page.get_by_role('button',name='New fictional family').click()
        page.get_by_label('Demo scenario').select_option('baseline')
        page.get_by_role('checkbox',name='I confirm',exact=False).check()
        page.get_by_role('button',name='Begin student assessment').click()
        expect(page.get_by_role('heading',name='The student perspective')).to_be_visible()
        page.set_viewport_size({'width':390,'height':844});assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        assert not errors,errors
        browser.close()
        print('Browser smoke checks passed: demo load, inference, scores, citations, response edit, reset, blank assessment and mobile width.')
finally:
    p.terminate();p.wait(timeout=10)
