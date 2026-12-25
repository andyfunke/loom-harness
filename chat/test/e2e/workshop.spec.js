const {test,expect}=require('@playwright/test');
const {launch,addModel}=require('./helpers');
const {startFake}=require('../fake-provider');
const fs=require('node:fs'),os=require('node:os'),path=require('node:path');

test('W1 · hidden project library activation and redraw through native chat',async()=>{
  const home=fs.mkdtempSync(path.join(os.tmpdir(),'loom-workshop-'));
  const fake=await startFake();
  let app;
  try{
    const launched=await launch(home);
    app=launched.app;
    const page=launched.page;
    expect(await app.evaluate(({BrowserWindow})=>BrowserWindow.getAllWindows().every(w=>!w.isVisible()))).toBe(true);
    await addModel(page,fake.url);
    await page.getByTestId('new-project').click();
    await page.getByTestId('name-input').fill('Workshop');
    await page.getByTestId('name-input').press('Enter');
    await page.locator('[data-testid="project-row"][data-name="Workshop"]').click();
    await page.getByRole('button',{name:'Daedalus'}).click();
    await page.getByRole('button',{name:'Activate revision'}).click();
    await expect(page.getByRole('button',{name:'Inspect',exact:true})).toBeVisible();
    await page.getByTestId('project-new-chat').click();
    await page.getByTestId('composer').fill('Hecate compose a proposal');
    await page.getByTestId('composer').press('Enter');
    await expect(page.locator('#workshop-history')).toContainText('complete',{timeout:15000});
    await expect(page.getByTestId('msg-assistant')).toContainText('Hello from fake.');
    expect(JSON.stringify(fake.requests)).toContain('hecate.compose');
  }finally{
    if(app)await app.close();
    await fake.close();
    fs.rmSync(home,{recursive:true,force:true});
  }
});
