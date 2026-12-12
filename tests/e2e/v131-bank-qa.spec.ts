import { test, expect } from '@playwright/test';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'../..');
const qs=JSON.parse(fs.readFileSync(path.join(root,'public/packs/it3190/questions.json'),'utf8')) as Array<{id:string;questionType:string;verificationStatus:string;options:Array<{id:string}>;correctOptionIds:string[];stem:string;hints:Array<unknown>;explanation:unknown}>;
const exams=JSON.parse(fs.readFileSync(path.join(root,'public/packs/it3190/exams.json'),'utf8')) as Array<{id:string;sourceType:string}>;
test('RC question/exam bank and practice smoke',async({page})=>{
 expect(qs).toHaveLength(286); expect(exams).toHaveLength(15);
 await page.goto('/subject/it3190/practice',{waitUntil:'domcontentloaded'}); await expect(page.locator('.es-qc')).toBeVisible({timeout:30000});
 await expect(page.getByText(/Bảng câu hỏi \(286\)/)).toHaveCount(0); // menu stays closed by default
 await page.screenshot({path:'docs/v1.3.1/release-final/screenshots-local/01-it3190-practice.png',fullPage:true});
 const q=qs.find(x=>x.verificationStatus==='VERIFIED'&&x.questionType==='single_choice'&&x.hints.length>0)!;
 await page.goto(`/subject/it3190/practice?q=${q.id}`,{waitUntil:'domcontentloaded'}); await expect(page.locator(`.es-qc[data-question-id="${q.id}"]`)).toBeVisible();
 await page.getByRole('button',{name:/Đánh dấu ôn lại/}).first().click(); await expect(page.getByRole('button',{name:/Bỏ đánh dấu câu hỏi/}).first()).toBeVisible();
 await page.getByRole('button',{name:/Gợi ý tiếp theo/}).first().click();
 const idx=q.options.findIndex(o=>q.correctOptionIds.includes(o.id)); await page.locator('.es-qc-option-trigger').nth(idx).click(); await page.getByRole('button',{name:'Kiểm tra đáp án'}).click(); await expect(page.locator('.es-qc-verdict--success')).toBeVisible();
 await page.goto('/subject/it3190/exams',{waitUntil:'domcontentloaded'}); await expect(page.locator('.ex-exam-card')).toHaveCount(15,{timeout:30000});
 await page.screenshot({path:'docs/v1.3.1/release-final/screenshots-local/02-it3190-exams.png',fullPage:true});
});
