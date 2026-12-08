// Drives the second desk online against the stand-in (app2_fake.js): sign in, home, the database dealing each
// record, deciding with the next record handed over, kept for review, a hold that lapsed and went to a colleague,
// a dropped connection, switching type and languages quickly, stopping, changing one's own decision, a decided
// record brought back by new news, each person's count, and a test account. Writes one line, RESULT {...} or
// ERROR ..., into #selftest.
(async () => {
  const F = window.__FAKE__, out = {};
  const tick = (ms = 20) => new Promise(r => setTimeout(r, ms));
  const until = async (f, n = 400) => { for (let i = 0; i < n; i++) { if (f()) return true; await tick(); } return false; };
  const say = t => { const pre = document.querySelector("#selftest"); pre.hidden = false; pre.textContent = t; };
  const stage = () => document.querySelector("#stage").innerHTML;
  const settled = () => until(() => !dealBusy && DEAL !== "asking" && DEAL !== "saving");
  const cOf = key => CARDS.find(c => c.key === key);
  const decideThrough = async () => {          // accept every change of the record on screen, or confirm it
    const k = card().key;
    if (stOf(card()).screen === "create") act("create"); else act("same");
    for (let g = 0; g < 30 && DEALT === k && DEAL === null; g++) act("accept");
    await settled();
    return k;
  };
  try {
    out.signInShown = await until(() => document.querySelector("#veil .signin"));
    document.querySelector("#em").value = "alex@nlb.gov.sg"; document.querySelector("#pw").value = "pw";
    act("signin");
    out.loaded = await until(() => !loading && CARDS.length && NPT_READY);
    out.cards = CARDS.length;
    // home first: how many are waiting, one button to go on, and nothing taken yet
    // Start names no record: the database chooses one when it is pressed
    out.startNamesNoRecord = /<button class="cta" data-act="start"><span><b>(Start|Continue)<\/b><\/span>/.test(stage());
    out.homeFirst = PAGE === "home" && /records? waiting for you/.test(stage()) && !!document.querySelector('[data-act="start"]') && F.rpcs.length === 0;
    const t = new Date(), today = `${t.getFullYear()}-${String(t.getMonth() + 1).padStart(2, "0")}-${String(t.getDate()).padStart(2, "0")}`;
    STATUS = { line: { date: today, text: "A quiet Saturday for the catalogue." } }; draw();
    out.dayLineShown = stage().includes("A quiet Saturday for the catalogue.");
    STATUS.line.date = "2000-01-01"; draw();
    out.staleLineHidden = !stage().includes("A quiet Saturday");
    out.noAllSaved = !/all saved/i.test(stage());
    // the survey: on Home only while switched on, and gone for a reviewer once opened, until the next round
    out.noSurveyWhenOff = !/data-survey/.test(stage());
    STATUS.survey = { url: "https://form.gov.sg/example", since: "2026-10-27" }; draw();
    const sv = document.querySelector("a[data-survey]");
    out.surveyShownWhenOn = !!sv && sv.getAttribute("href") === "https://form.gov.sg/example" && sv.target === "_blank";
    sv.addEventListener("click", e => e.preventDefault()); sv.click(); draw();
    out.surveyGoneOnceOpened = !/data-survey/.test(stage());
    STATUS.survey = { url: "https://form.gov.sg/example", since: "2027-01-27" }; draw();
    out.surveyBackNextRound = /data-survey/.test(stage());
    STATUS.survey = { url: "javascript:alert(1)", since: "2027-01-28" }; draw();
    out.surveyOnlyHttps = !/data-survey/.test(stage());
    delete STATUS.survey; try { localStorage.removeItem(SURVEY_SEEN); } catch (e) {} draw();
    act("settings");
    out.allFourLanguagesOffered = [...document.querySelectorAll("#veil .lang input")].map(x => x.value).join() === "en,zh,ms,ta";
    act("savelangs");
    out.langsStayHome = PAGE === "home" && !document.querySelector("#veil") && F.rpcs.length === 0;
    // the practice round: the languages, two cards from the page itself, then a look at three pages, a note at each
    // step. It writes nothing: no hold, no decision, nothing in the reviewer's own list; only the languages are kept
    const pr0 = { rpcs: F.rpcs.length, reviews: F.reviews.length, log: LOG.length, unsent: Object.keys(UNSENT).length }, langs0 = langs.slice();
    out.practiceOffered = /data-act="practice"/.test(stage());
    act("practice");
    const boxes = () => [...document.querySelectorAll("#stage .lang input")];
    out.practiceLanguagesFirst = PAGE === "practice" && /Practice 1 of 6/.test(stage()) && !card() && boxes().length === 4
      && boxes().filter(x => x.checked).map(x => x.value).join() === langs0.join() && /your languages are kept/.test(stage());
    boxes().forEach(x => { x.checked = false; }); act("practicelangs");
    out.practiceNeedsALanguage = PRACTICE.i === 0 && langs.join() === langs0.join();
    boxes().forEach(x => { x.checked = langs0.includes(x.value) || x.value === "ms"; }); act("practicelangs");
    out.practiceLanguagesKept = PRACTICE.i === 1 && langs.includes("ms") && JSON.parse(localStorage.getItem("proto-langs")).includes("ms");
    out.practiceUpdateFirst = PAGE === "practice" && /Practice 2 of 6/.test(stage()) && !card().isNew && stOf(card()).screen === "who"
      && /Possible TTE records \(4\)/.test(stage()) && /Record 1 of 4/.test(stage()) && /None of these\?/.test(stage()) && /Same record/.test(stage());
    act("same");
    out.practiceChangeNoted = stOf(card()).screen === "change" && /Change 1 of 3/.test(stage()) && /nothing in TTE yet/.test(stage());
    for (let g = 0; g < 20 && PRACTICE.i === 1; g++) act("accept");
    out.practiceCreateSecond = /Practice 3 of 6/.test(stage()) && card().isNew && stOf(card()).screen === "create" && /_People/.test(stage())
      && /Possible TTE records \(5\)/.test(stage()) && !document.querySelector(".rtabs button.on") && /None of these\?/.test(stage()) && !/data-act="newrec"/.test(stage());
    act("create");
    const tour = () => document.querySelector("#stage .tour");
    out.practiceResults = /Practice 4 of 6/.test(stage()) && !!tour() && tour().inert && /Alan Chan/.test(tour().innerHTML)
      && document.querySelector('.navi[data-nav="results"]').classList.contains("on");
    act("done", { dataset: { i: "0" } });   // a page's own button, refused in practice
    act("practicenext"); out.practiceAnalytics = /Practice 5 of 6/.test(stage()) && /<h1>Analytics/.test(stage());
    act("practicenext"); out.practiceDownloads = /Practice 6 of 6/.test(stage()) && /Approved changes/.test(stage());
    act("practicenext"); out.practiceEnds = PAGE === "practice" && !card() && /practice<\/h2>/.test(stage());
    out.practiceWritesNothing = F.rpcs.length === pr0.rpcs && F.reviews.length === pr0.reviews && LOG.length === pr0.log
      && Object.keys(UNSENT).length === pr0.unsent && !LOG.some(x => /^practice:/.test(x.key)) && !LOG.some(x => x.done);
    act("practice"); act("practiceend");
    out.practiceSkips = PAGE === "home" && !PRACTICE && !/class="coach"/.test(stage()) && !document.querySelector("#veil");
    keepLangs(langs0);
    // a card's two stamps: the other choice on the left, the way forward on the right in green
    const pair = actions(["same", "Same record", "", "go"], ["discard", "No thanks", "", "red"], []);
    out.greenOnTheRight = pair.indexOf("stamp red") < pair.indexOf("stamp go");
    // Feedback 3: a date's day, month and year are one change, TTE's parts kept in grey; accepted, each part that
    // changes is its own field on the sheet
    const dc = CARDS.find(x => !x.isNew && ordered(x).length && !reopened(x) && x.picked !== ordered(x)[0].uid) || CARDS.find(x => !x.isNew && ordered(x).length);
    const dOpt = ordered(dc)[0], keepExtra = dOpt.extra, keepDates = dOpt.dates, keepS = S[dc.key];
    dOpt.extra = [{ field: "Day Started (dd)", strategy: "REPLACE", adding: "16", existing: ["01"] }, { field: "Month Started (mm)", strategy: "APPEND", adding: "9", existing: ["07"] }];
    dOpt.dates = { "Day Started (dd)": "01", "Month Started (mm)": "07", "Year Started (yyyy)": "2026" };
    S[dc.key] = undefined;
    const dst = stOf(dc), drows = rowsFor(dc, dOpt), dk = drows.findIndex(r => r.date);
    out.dateIsOneChange = drows.filter(r => r.date).length === 1 && !drows.some(r => /\((dd|mm|yyyy)\)$/.test(r.field));
    Object.assign(dst, { screen: "change", chosen: 0, cand: 0, ch: dk });
    const dhtml = change(dc, dst);
    out.dateShownWhole = /Set date started to this\?/.test(dhtml) && /Date started after you accept/.test(dhtml) && /<s class="old">1 Jul 2026<\/s>/.test(dhtml)
      && /class="newv">16<\/span> <span class="newv">Sep<\/span> <span class="old" title="Kept from TTE[^"]*">2026<\/span>/.test(dhtml) && /leave date started as it is/.test(dhtml);
    const sheet = acceptedOf(dc, dst, drows[dk], dk).filter(a => a.proposed !== a.current).map(a => `${a.field}:${a.current}>${a.proposed}`).join();
    out.dateAcceptWritesParts = sheet === "Day Started (dd):01>16,Month Started (mm):07>09";
    dst.edit[dk] = true; out.dateEditBoxes = (change(dc, dst).match(/class="din"/g) || []).length === 3;
    dateOf(dst, dk, drows[dk]).Year = "2025";
    out.dateEditedYearWritten = acceptedOf(dc, dst, drows[dk], dk).some(a => a.field === "Year Started (yyyy)" && a.current === "2026" && a.proposed === "2025");
    const born = rowsFor(dc, Object.assign({}, dOpt, { extra: [{ field: "Birth Year (yyyy)", strategy: "REPLACE", adding: "1974", existing: ["1973"] }], dates: {} }));
    out.birthDateOneChange = born.length >= 1 && born[0].field === "Date of birth" && born[0].existing[0] === "1973";
    const ev = rowsFor(dc, Object.assign({}, dOpt, { extra: [{ field: "Day", strategy: "REPLACE", adding: "17", existing: [] }, { field: "Month", strategy: "APPEND", adding: "11", existing: ["10"] }], dates: { Year: "2026" } }));
    const evAt = ev.findIndex(r => r.date);
    Object.assign(dst, { ch: evAt }); dst.val = {}; dst.edit = {};
    out.eventDateOneChange = ev.filter(r => r.date).length === 1 && ev[evAt].field === "Event date" && ev[evAt].existing[0] === "Oct 2026"
      && acceptedOf(dc, dst, ev[evAt], evAt).filter(a => a.proposed !== a.current).map(a => `${a.field}:${a.current}>${a.proposed}`).join() === "Day:>17,Month:10>11";
    dOpt.extra = keepExtra; dOpt.dates = keepDates; S[dc.key] = keepS;
    out.fieldNamed = fieldLabel("Day Started (dd)") === "Day started" && fieldLabel("Description") === "Description" && fieldLabel("Affiliations(groupName)") === "Affiliations";
    out.sourceDateHasYear = /2026/.test(dayOf("2026-09-16"));
    out.outletNamed = outletOf("https://www.beritaharian.sg/singapura/x") === "Berita Harian" && outletOf("https://www.tamilmurasu.com.sg/singapore/x") === "Tamil Murasu";
    // search: TTE's vocabularies by their own names, in the filter and on every result; a historical event by its own,
    // which the index names (its type, EVENT, does not)
    const sc = CARDS.find(x => !x.isNew), keepSt = S[sc.key], person = INDEX.find(r => r[2] === "PERSON");
    INDEX.push(["hx1", "Japanese Occupation of Singapore", "EVENT", "", "", "_Historical_Events"]); RECVOCAB = null;
    const tags = q => [...hitsHtml(sc, q).matchAll(/<span class="tt voc">([^<]+)<\/span>/g)].map(m => m[1]);
    const vocOpts = [...findBox(sc, { ...stOf(sc), finding: true, query: "" }).matchAll(/<option value="([^"]+)"/g)].map(m => m[1]).join();
    out.searchByVocabulary = vocOpts === "all," + Object.keys(VOCABS).join() && Object.keys(VOCABS).length === 9
      && tags("japanese occupation").includes("_Historical_Events") && tags(person[1]).length > 0 && tags(person[1]).every(t => t in VOCABS)
      && recVocab("hx1", "EVENT") === "_Historical_Events" && recVocab(person[0], "PERSON") === "_People";
    stOf(sc).stype = "_Historical_Events";
    out.searchFiltersByVocabulary = tags("singapore").length > 0 && tags("singapore").every(t => t === "_Historical_Events");
    INDEX.pop(); RECVOCAB = null; S[sc.key] = keepSt;
    // a record to create: a field naming records says whether TTE has each one, and any value can be left out with ×,
    // which keeps it off the sheet and is saved with the decision
    const nc = CARDS.find(x => x.isNew && x.newsLinked && x.newsLinked.Awards), nst = fresh(nc);
    const nShown = nc.newsFields.filter(f => f.key !== "Description").slice(0, 5).reduce((n, f) => n + fieldVals(f).length, 0);
    out.newRecordValuesCanBeLeftOut = (create(nc, nst).match(/data-act="nout"/g) || []).length === nShown;
    out.newRecordSaysWhatTteHas = /not in TTE/.test(create(nc, nst));
    const award = nc.newsFields.findIndex(f => f.key === "Awards");
    nst.out["n" + award + ":0"] = true;
    const nx = { kind: "created", entity: nc.entity, entityEn: nc.entityEn, ctype: nc.type, newsFields: nc.newsFields, leftOut: leftOutOf(nc, nst), accepted: [], when: new Date() };
    out.newRecordLeftOutStruck = /class="nvi out"/.test(create(nc, nst));
    out.newRecordLeftOutOffSheet = nx.leftOut.length === 1 && nx.leftOut[0].field === "Awards"
      && !changesRows([nx]).some(r => r[2] === "Awards") && changesRows([nx]).some(r => r[2] === "Affiliations(groupName)");
    // a quote says which language it is in, so Chinese and Tamil get their own fonts and Tamil its wider lines
    const zc = CARDS.find(x => (x.sources[0].link || "").includes("zaobao") && x.sources[0].original);
    const zhtml = newsBlock(zc, { i: 0, pills: [0], act: "src", names: [zc.entity] });
    out.quoteSaysItsLanguage = /<blockquote lang="zh">/.test(zhtml) && /<p class="tr" lang="en">/.test(zhtml);
    // and any value can be edited: the sheet carries the edit, and the decision keeps what was changed
    const ast = fresh(nc), aff = nc.newsFields.findIndex(f => f.key === "Affiliations(groupName)");
    ast.nedit = true;
    out.newRecordEditBoxes = (create(nc, ast).match(/class="cin nin"/g) || []).length === nShown && /<textarea class="dta nin"/.test(create(nc, ast));
    ast.nval[aff + ":0"] = "KK Women's and Children's Hospital";
    const ex = { kind: "created", entity: nc.entity, newsFields: nc.newsFields, fields: finalFields(nc, ast), edited: editedOf(nc, ast), leftOut: [], accepted: [], when: new Date() };
    out.newRecordEditOnSheet = changesRows([ex]).some(r => r[2] === "Affiliations(groupName)" && r[4] === "KK Women's and Children's Hospital")
      && ex.edited.length === 1 && toDecision(ex, nc).fields.length === ex.fields.length && toDecision(ex, nc).edited.length === 1;
    out.newRecordLeftOutSaved = toDecision(nx, nc).leftOut.length === 1 && fromDecision(toDecision(nx, nc), nc).leftOut.length === 1;
    // a record to create from a Chinese article: on the sheet under its English name, in TTE's English vocabulary, with
    // TTE's link to the Chinese name (ENGtoCHI); Edit opens both names; emptied, the Chinese name stays off the sheet
    const zx0 = () => ({ kind: "created", entity: zn.entity, accepted: [], when: new Date(), fields: [] });
    const zn = { ...nc, type: "PERSON", entity: "陈劲龙", entityEn: "Chen, Jinlong" }, zst = fresh(zn);
    const zrows = st => changesRows([{ kind: "created", entity: zn.entity, entityEn: zn.entityEn, ctype: zn.type, fields: finalFields(zn, st), names: namesOf(zn, st), vocab: vocabFor(zn, st), leftOut: [], accepted: [], when: new Date() }]);
    out.newRecordVariantRow = zrows(zst).some(r => r[2] === "ENGtoCHI" && r[4] === "陈劲龙") && zrows(zst).some(r => r[2] === "Name" && r[4] === "Chen, Jinlong")
      && zrows(zst).some(r => r[2] === "Key Vocabulary" && r[4] === "_People") && zrows(zst).slice(1).every(r => r[1] === "Chen, Jinlong")
      && !zrows(zst).some(r => r[2] === "TTE file" || r[2] === "Non-English name") && /<p class="orig">陈劲龙<\/p>/.test(create(zn, zst));
    // the Key Vocabulary: chosen by the desk from the type, changeable; one TTE keeps no Chinese names in takes none
    out.vocabDropdown = /<select class="ctype" id="ctype" aria-label="Key Vocabulary">/.test(create(zn, zst)) && /<option value="_People" selected>/.test(create(zn, zst));
    zst.vocab = "_Programmes";
    out.vocabWithoutChinese = !zrows(zst).some(r => r[2].startsWith("ENGto")) && zrows(zst).some(r => r[2] === "Key Vocabulary" && r[4] === "_Programmes")
      && /not kept in _Programmes/.test(create(zn, zst)) && toDecision({ ...zx0(), vocab: vocabFor(zn, zst) }, zn).vocab === "_Programmes";
    zst.vocab = undefined;
    zst.nedit = true;
    out.newRecordNamesEditable = (create(zn, zst).match(/class="cin nin nname/g) || []).length === 2;
    // a Qualifier: an empty box under Edit, in nothing until written; written, its own row and in the record's name
    const qst = fresh(zn); qst.nedit = true;
    const qrows = () => changesRows([{ kind: "created", entity: zn.entity, entityEn: zn.entityEn, ctype: zn.type, fields: finalFields(zn, qst), names: namesOf(zn, qst), vocab: vocabFor(zn, qst), leftOut: [], accepted: [], when: new Date() }]);
    out.qualifierEmptyUnlessWritten = /class="cin nin nqual" data-i="qual" data-j="0" value=""/.test(create(zn, qst))
      && !qrows().some(r => r[2] === "Qualifier") && !finalFields(zn, qst).some(f => f.key === "Qualifier");
    qst.nval["qual:0"] = "Writer";
    out.qualifierWhenWritten = qrows().some(r => r[2] === "Qualifier" && r[4] === "Writer") && qrows().slice(1).every(r => r[1] === "Chen, Jinlong (Writer)");
    zst.nval["name:en"] = "Chen, Jin Long"; zst.nval["name:0"] = "陈锦龙";
    const zx = { kind: "created", entity: zn.entity, entityEn: zn.entityEn, ctype: zn.type, fields: finalFields(zn, zst), edited: editedOf(zn, zst), names: namesOf(zn, zst), leftOut: leftOutOf(zn, zst), accepted: [], when: new Date() };
    const zd = toDecision(zx, zn);
    out.newRecordNamesSaved = zd.names.name === "Chen, Jin Long" && zd.names.variants.join() === "陈锦龙" && fromDecision(zd, zn).names.variants.join() === "陈锦龙"
      && zd.edited.some(e => e.field === "Name" && e.to === "Chen, Jin Long") && zd.edited.some(e => e.field === "Non-English name" && e.to === "陈锦龙")
      && zrows(zst).some(r => r[2] === "ENGtoCHI" && r[4] === "陈锦龙");
    zst.nval["name:0"] = " "; zst.nval["name:en"] = "";
    out.newRecordVariantEmptied = !zrows(zst).some(r => r[2].startsWith("ENGto")) && zrows(zst).some(r => r[2] === "Name" && r[4] === "Chen, Jinlong")
      && leftOutOf(zn, zst).some(o => o.field === "Non-English name" && o.value === "陈劲龙");
    out.englishRecordNoVariantRow = !changesRows([{ ...ex, entityEn: "", names: namesOf(nc, ast) }]).some(r => r[2].startsWith("ENGto"));
    // the variant name: asked for a Chinese name TTE lacks, not for one it holds; and it can be corrected or replaced
    out.variantAsked = rowsFor(cOf(F.mineKey), ordered(cOf(F.mineKey))[0]).some(r => r.variant);
    out.variantNotAskedWhenHeld = !rowsFor(cOf(F.theirReview), ordered(cOf(F.theirReview))[0]).some(r => r.variant);
    // TTE's names in other languages beside the record, so a name not asked because TTE holds it is seen to be held:
    // the one the news gives marked, Malay told from English by the vocabulary it is filed in, an English variant left out
    const sit = cOf("uid:18491949"), whoOf = c => window.who(c, Object.assign(fresh(c), { screen: "who", cand: 0 }));
    NPT_LANG["18491949"] = "C.CM";
    const sitHtml = whoOf(sit);
    out.tteNamesBesideRecord = sitHtml.includes("In other languages: Chinese 新加坡理工大学 <small>(as in the news)</small> &middot; Chinese 新加坡科技学院 &middot; Malay Institut Teknologi Singapura</p>")
      && heldIn("18491949", [], "MAY").join() === "Institut Teknologi Singapura";
    delete NPT_LANG["18491949"];
    out.noTteNamesNoLine = !whoOf(sit).includes("In other languages");
    const vc = cOf(F.mineKey), vrow = rowsFor(vc, ordered(vc)[0]).findIndex(r => r.variant);
    const vst = Object.assign(fresh(vc), { screen: "change", chosen: 0, ch: vrow }), vhtml = change(vc, vst);
    out.variantEditable = /data-act="edit"/.test(vhtml) && /data-m="replace"/.test(vhtml) && /Non-English names after you accept/.test(vhtml) && !/in TTE now/.test(vhtml);
    vst.val[vrow] = ["雪城 (edited)"]; vst.mode[vrow] = "replace";
    const vgot = acceptedOf(vc, vst, rowsFor(vc, ordered(vc)[0])[vrow], vrow);
    out.variantEditSaved = vgot.field === "Non-English name" && vgot.proposed === "雪城 (edited)";
    // on the sheet: the record as TTE names it, and TTE's link to the name
    const vsheet = changesRows([{ kind: "approved", uid: ordered(vc)[0].uid, rec: ordered(vc)[0].name, entity: vc.entity, accepted: [vgot], when: new Date() }])[1];
    out.variantOnSheetAsEngToChi = vsheet[1] === ordered(vc)[0].name && vsheet[2] === "ENGtoCHI" && vsheet[4] === "雪城 (edited)";
    // Tamil by its script; Malay only from a Berita Harian article whose name the model gave an English form; never
    // where TTE keeps no such names
    const vo = ordered(vc)[0];
    out.tamilNameAsked = variantRows({ ...vc, entity: "ஸ்னோ சிட்டி" }, vo).length === 1 && engTo("ஸ்னோ சிட்டி") === "ENGtoTAM";
    out.malayNameAsked = variantRows({ ...vc, entity: "Kota Salji", entityEn: vo.name, sources: [{ link: "https://www.beritaharian.sg/x" }] }, vo).length === 1 && engTo("Kota Salji") === "ENGtoMAY"
      && !variantRows({ ...vc, entity: vo.name, entityEn: "", sources: [{ link: "https://www.beritaharian.sg/x" }] }, vo).length
      && !variantRows({ ...vc, entity: "Kota Salji", entityEn: vo.name, sources: [{ link: "https://www.straitstimes.com/x" }] }, vo).length;
    out.noNameWhereTteKeepsNone = !variantRows(vc, { ...vo, rtype: "PROGRAMME" }).length && !variantRows({ ...vc, entity: "Encik Salji", entityEn: "Salji", sources: [{ link: "https://www.beritaharian.sg/x" }] }, { ...vo, rtype: "PERSON" }).length;
    // every name the articles give is asked, each with its own articles: an English card name once put out the others
    const zb = "https://www.zaobao.com.sg/n", tm = "https://www.tamilmurasu.com.sg/n";
    const both = variantRows({ ...vc, entity: vo.name, entityEn: "", names: [{ name: "雪城", lang: "CHI", sources: [zb] }, { name: "ஸ்னோ சிட்டி", lang: "TAM", sources: [tm] }] }, vo);
    out.everyNameAsked = both.map(r => r.adding).join() === "雪城,ஸ்னோ சிட்டி" && both[0].supporters.join() === zb && both[1].supporters.join() === tm;

    // Start: the record already on this reviewer's desk comes back first, taken again by name
    act("start"); await settled();
    const who = () => document.querySelector("#who");
    out.realAccountNamed = !who().hidden && !who().classList.contains("test") && /Signed in as/.test(who().textContent) && /saved/.test(who().textContent);
    out.firstIsMine = DEALT === F.mineKey && F.rpcs.includes("claim_card:" + F.mineKey) && !F.rpcs.some(r => r.startsWith("take_next"));
    // no key takes a step back or moves to another record: a stray key must never undo or skip
    if (stOf(card()).screen !== "create") {
      act("same"); const before = stOf(card()).screen, held = DEALT;
      ["Backspace", "ArrowLeft", "ArrowRight"].forEach(k => document.dispatchEvent(new KeyboardEvent("keydown", { key: k, bubbles: true })));
      out.keysDoNothing = before === "change" && stOf(card()).screen === "change" && DEALT === held;
    }
    // deciding it: saved through decide(), the record given back and the next handed over in the same call
    const k1 = await decideThrough();
    const mine = F.reviews.filter(r => r.card_key === k1);
    out.saved = mine.length === cOf(k1).pids.length && mine.every(r => r.reviewer === "u1" && r.verdict === "approve");
    out.savedVariant = mine.length && (mine[0].decision.rows || []).some(r => r.field === "Non-English name" && r.proposed.split(" | ").includes(cOf(k1).entity));
    out.oneCallPerRecord = F.rpcs.filter(r => r === "decide:" + k1).length === 1 && !F.rpcs.some(r => r.startsWith("release_card:" + k1));
    out.nextDealt = !!DEALT && DEALT !== k1 && F.mine().length === 1 && F.mine()[0] === DEALT;
    out.othersNeverDealt = DEALT !== F.theirs && DEALT !== F.theirReview && !F.direct;
    // switching the type and the languages quickly: one record held at most, and the page shows the one the database gave
    const sel = document.querySelector("#group"), groups = [...sel.options].map(o => o.value);
    for (let r = 0; r < 3; r++) for (const g of groups) { sel.value = g; sel.dispatchEvent(new Event("change")); await tick(2); }
    await settled();
    out.oneHoldAfterTypes = F.mine().length <= 1 && (F.mine()[0] || null) === DEALT;
    // updating and creating apart: a new person is under "Create new records", never "People"; the groups never move
    const newP = CARDS.find(c => c.isNew && c.type === "PERSON");
    out.newRecordsApart = !!newP && groupOf(newP) === "new records" && CARDS.filter(c => groupOf(c) === "people").every(c => !c.isNew)
      && groups.join() === "all,people,organisations,other changes,new records";
    for (const ls of [["zh"], ["en"], ["en", "zh"], ["zh"], ["en", "zh"]]) {
      act("settings"); document.querySelectorAll("#veil .lang input").forEach(x => { x.checked = ls.includes(x.value); }); act("savelangs"); await tick(2);
    }
    await settled();
    out.oneHoldAfterLanguages = F.mine().length <= 1 && (F.mine()[0] || null) === DEALT;
    sel.value = "all"; sel.dispatchEvent(new Event("change")); await settled();
    // kept for review: saved as unsure, and never dealt back to the one who kept it
    const k2 = DEALT;
    act("keep"); await settled();
    out.keptSavedUnsure = F.reviews.some(r => r.card_key === k2 && r.verdict === "unsure" && r.decision.kept_by.includes("u1"));
    // a slip undone at once: a line above the next record, and Undo brings the record back to be decided again
    out.undoOffered = /class="notice undo"/.test(stage()) && !!UNDO && UNDO.key === k2;
    document.querySelector('button[data-act="undo"]').click(); await settled();
    out.undoBringsItBack = DEALT === k2 && REDO.has(k2) && !UNDO && card().key === k2;
    act("keep"); await settled();
    out.undoThenDecideAgain = LOG.filter(x => x.key === k2).length === 1 && DEALT !== k2;
    // the next click on anything else lets the decision stand
    document.querySelector("#stage").click();
    out.undoGoesAtNextClick = !UNDO && !/class="notice undo"/.test(stage());
    // a colleague's record kept for review is offered, with who kept it
    const kc = cOf(F.keptByJo);
    out.keptByColleagueOffered = openFor(kc) && /Jo kept this for review/.test(cardNote(kc));
    // away an hour: the hold lapsed and a colleague took the record. The late decision is not kept, and they are told
    const k3 = DEALT; F.steal(k3);
    act("keep"); await settled(); await until(() => DEALT && DEALT !== k3);
    out.lateDecisionRefused = !F.reviews.some(r => r.card_key === k3 && r.reviewer === "u1") && /went to a colleague while you were away/.test(NOTICE) && !LOG.some(x => x.key === k3) && DEALT !== k3;
    // the same, found by the renewal rather than by a decision
    const k4 = DEALT; F.steal(k4);
    await renewNow(); await settled();
    out.renewalFindsItGone = /went back to the pile/.test(NOTICE) && DEALT !== k4 && F.mine().length <= 1;
    // a renewal keeps the record while the reviewer works
    const k4b = DEALT; F.shift = 50 * 60000; await renewNow(); F.shift = 0;
    out.renewalKeeps = DEALT === k4b && F.rpcs.includes("renew_card:" + k4b) && F.mine()[0] === k4b;
    // three hours away, and nobody took the record: the first mouse movement renews the hold, and it is still theirs
    const kb = DEALT; lastActive = Date.now() - 3 * 3600e3; F.shift = 3 * 3600e3;
    document.dispatchEvent(new PointerEvent("pointermove")); await tick(80); F.shift = 0;
    out.backAndStillMine = DEALT === kb && F.mine()[0] === kb && F.rpcs.filter(r => r === "renew_card:" + kb).length >= 2;
    // three hours away, and a colleague took it: coming back to the window moves the screen on, and says why, before any click
    const kt = DEALT; F.steal(kt); lastActive = Date.now() - 3 * 3600e3;
    window.dispatchEvent(new Event("focus")); await tick(80); await settled();
    out.backAndTakenToldFirst = DEALT !== kt && /went back to the pile while you were away/.test(NOTICE);
    // (the colleague's other records go back, so there is still work for the checks below)
    F.claims = F.claims.filter(h => h.reviewer !== "u2" || h.card_key === F.theirs);
    if (!DEALT) { act("start"); await settled(); }
    // a dropped connection: the decision is kept here and said to be unsaved; it goes up when the connection is back
    const k5 = DEALT; F.fail = true;
    act("keep"); await until(() => DEAL === "unsaved");
    out.unsavedKept = !!UNSENT[k5] && /Not saved yet/.test(stage()) && F.mine()[0] === k5;
    if (!out.unsavedKept) out.unsavedDetail = [k5, DEAL, DEALT, Object.keys(UNSENT), F.mine(), F.claims.map(h => h.card_key + ":" + h.reviewer)];
    F.fail = false; act("resend"); await settled();
    out.unsavedSent = !UNSENT[k5] && F.reviews.some(r => r.card_key === k5) && DEALT !== k5;
    // stop for now: the record is given back, and home says what is left (Jo has finished, so there is one to take)
    F.claims = F.claims.filter(h => h.reviewer !== "u2");
    act("start"); await settled();
    const ks = DEALT;
    out.dealtAfterColleagueLeft = !!ks;
    act("stopnow"); await until(() => F.mine().length === 0);
    out.stopReleases = F.rpcs.includes("release_card:" + ks) && F.mine().length === 0 && PAGE === "home" && /still waiting/.test(stage());
    if (!out.stopReleases) out.stopDetail = [ks, F.mine(), PAGE, HOMENOTE];
    // change one's own decision: taken back by name, decided again, and the sheet keeps one line for it
    const i1 = LOG.findIndex(x => x.key === k1);
    act("redo", { dataset: { i: String(i1) } }); await until(() => DEALT === k1 && DEAL === null);
    out.redoTaken = DEALT === k1 && /changing your decision/.test(stage());
    act("discard"); await settled();
    out.redoReplaced = F.reviews.filter(r => r.card_key === k1).every(r => r.verdict === "reject" && r.reviewer === "u1") && LOG.filter(x => x.key === k1).length === 1;
    act("stopnow");
    // new news about a record a colleague decided: it comes back for the new proposal only
    const rc = F.deck.find(d => d.key === F.theirReview).card;
    rc.pids.push(99999);
    rc.sources.push({ pid: 99999, link: "https://www.zaobao.com/news/singapore/story20261231-1", date: "2026-12-31", article: "new", says: "", quote: "", original: "", name: rc.entity });
    // every source of the new change is the new article, its values' too: what the decided article said is not asked again
    const newLink = "https://www.zaobao.com/news/singapore/story20261231-1";
    rc.changes.push({ ...F.newChange, from: newLink, supporters: [newLink],
                      perValue: (F.newChange.perValue || []).map(p => ({ ...p, sources: [newLink] })),
                      saidBy: (F.newChange.saidBy || []).map(x => ({ ...x, from: newLink })) });
    CARDS.find(c => c.key === F.theirReview).pids = rc.pids.slice();
    Object.assign(CARDS.find(c => c.key === F.theirReview), JSON.parse(JSON.stringify(rc)));
    act("start"); await settled();
    const back = card(), asked = back ? rowsFor(back, ordered(back)[0]) : [];
    out.reopenedDealt = DEALT === F.theirReview;
    out.onlyNewAsked = asked.length === 1 && asked[0].field === F.newChange.field;
    out.reopenedNote = /Decided before by Jo/.test(stage());
    out.reopenedShowsNewArticle = back && back.sources[stOf(back).src].pid === 99999;
    act("stopnow");
    // Only what an article in the reviewer's languages says (sql/23_desk_languages.sql). One record, a Zaobao and a
    // Tamil Murasu article: awards only in Chinese, a title only in Tamil, affiliations one from each. A reader of
    // English and Chinese is asked the awards and the Chinese affiliation, and their decision leaves the Tamil
    // article's proposal open; a reader of Tamil is then dealt the record for the title and the Tamil affiliation.
    {
      const zl = "https://www.zaobao.com/news/singapore/story20270101-1", tl = "https://www.tamilmurasu.com.sg/singapore/story20270101-2";
      const lk = "uid:lang-test", base = JSON.parse(JSON.stringify(cOf(F.mixed)));
      const src = (pid, link) => ({ pid, link, date: "2027-01-01", article: "a", says: "", quote: "q", original: "", name: base.entity });
      const one = (field, link, value) => ({ field, strategy: "APPEND", verb: "Add to", existing: [], adding: value, result: value, from: link,
                                             supporters: [link], saidBy: [{ from: link, value }], perValue: [{ value, sources: [link], variants: [] }] });
      const lcard = { ...base, key: lk, pids: [88001, 88002], sources: [src(88001, zl), src(88002, tl)], isNew: false, isFlag: false,
                      changes: [one("Awards", zl, "Medal Z"), one("Title", tl, "Title T"),
                                { ...one("Affiliations(groupName)", zl, "Org Z | Org T"), supporters: [zl, tl],
                                  saidBy: [{ from: zl, value: "Org Z" }, { from: tl, value: "Org T" }],
                                  perValue: [{ value: "Org Z", sources: [zl], variants: [] }, { value: "Org T", sources: [tl], variants: [] }] }],
                      // its name in each article's language, each asked of a reader of that language, on the second pass too
                      names: [{ name: "梅测试", lang: "CHI", sources: [zl] }, { name: "சோதனை பெயர்", lang: "TAM", sources: [tl] }] };
      F.deck.push({ key: lk, card: JSON.parse(JSON.stringify(lcard)) }); CARDS.push(JSON.parse(JSON.stringify(lcard)));
      const lc = cOf(lk), lo = () => ordered(lc).find(o => o.uid === lc.picked) || ordered(lc)[0];
      const fieldsAsked = () => rowsFor(lc, lo()).map(r => r.field + "=" + (r.vals0 || splitVals(r.adding)).join("+")).sort().join(",");
      langs = ["en", "zh"];
      out.langChineseAsked = fieldsAsked() === "Affiliations(groupName)=Org Z,Awards=Medal Z,Non-English name=梅测试";
      out.langLeftForTamil = [...leftLinks(lc, lo())].join() === tl && /left for a reader of Tamil/.test(cardNote(lc));
      act("start"); await settled();
      out.langChineseDealt = DEALT === lk;
      if (out.langChineseDealt) await decideThrough();
      const rv = pid => F.reviews.filter(r => r.pid === pid);
      out.langTamilLeftOpen = rv(88001).length === 1 && rv(88002).length === 0;
      if (!out.langTamilLeftOpen) out.langTamilDetail = [rv(88001).length, rv(88002).length, F.rpcs.slice(-4)];
      act("stopnow"); await settled();
      // a reader of Chinese is not dealt it again; a reader of Tamil is, for what only Tamil Murasu says
      out.langNotBackToChinese = !openFor(lc);
      langs = ["ta"];
      out.langOpenForTamil = openFor(lc);
      out.langTamilAsked = fieldsAsked() === "Affiliations(groupName)=Org T,Non-English name=சோதனை பெயர்,Title=Title T";
      act("start"); await settled();
      out.langTamilDealt = DEALT === lk && /Waiting for a reader of Tamil/.test(stage());
      act("stopnow"); await settled();
      langs = ["en", "zh"];
      // a new record: a field only the Tamil article gives is not shown, not created, and kept as left out
      const nb = JSON.parse(JSON.stringify(CARDS.find(c => c.isNew)));
      const nc = { ...nb, key: "new:lang-test", sources: [src(88003, zl), src(88004, tl)], pids: [88003, 88004],
                   newsFields: [{ key: "Occupation", value: "Writer" }, { key: "Awards", value: "Medal T" }],
                   newsSaid: { Occupation: [zl], Awards: [tl] }, newsFrom: { Occupation: zl, Awards: tl },
                   names: [{ name: "梅测试", lang: "CHI", sources: [zl] }, { name: "சோதனை பெயர்", lang: "TAM", sources: [tl] }] };
      const nst = fresh(nc);
      out.langNewFieldsShown = finalFields(nc, nst).map(f => f.key).join() === "Occupation"
        && leftOutOf(nc, nst).some(x => x.field === "Awards" && x.unread) && /left out of the new record/.test(cardNote(nc));
      // its names: the Chinese one shown and on the sheet, the Tamil one kept as left out for a reader of Tamil
      out.langNewNames = namesOf(nc, nst).variants.join("|") === "梅测试|" && /<p class="orig">梅测试<\/p>/.test(create(nc, nst))
        && !/சோதனை/.test(create(nc, nst)) && newLeftLinks(nc).has(tl)
        && leftOutOf(nc, nst).some(x => x.field === "Non-English name" && x.value === "சோதனை பெயர்" && x.unread);
    }
    // each person's count, for fairness
    PAGE = "results"; VIEW = "team"; draw();
    out.perPerson = /Who decided how many/.test(stage()) && /Alex/.test(stage()) && /Jo/.test(stage());
    PAGE = "home"; draw();
    // the reader's language first: an English reader sees the English article of a mixed card
    langs = ["en"];
    out.englishFirst = fresh(cOf(F.mixed)).src === cOf(F.mixed).sources.findIndex(s => !/zaobao/.test(s.link));
    // Home's numbers add up to the total, and the big number plus the other languages is what is still to decide
    PAGE = "home"; draw();
    const hd = homeData(), still = hd.segs.find(s => s[0] === "wait")[1];
    out.homeAddsUp = hd.segs.reduce((a, s) => a + s[1], 0) === hd.total && hd.n + hd.other === still && hd.other > 0
      && new RegExp(`${still} still to decide`).test(stage())
      // what only other languages' readers can decide, by language. Counted by proposal: a record an English reader
      // has decided still waits for a Chinese reader while its Chinese article's proposal is open
      && hd.elsewhere.length > 0 && hd.elsewhere.every(([name, k]) => new RegExp(`${name} ${k}`).test(stage().replace(/<[^>]+>/g, " ").replace(/\s+/g, " ")))
      && /Waiting in other languages/.test(stage());
    langs = ["en", "zh"];
    // a record confirmed with nothing to change is not on the changes sheet
    out.noConfirmOnlyRows = changesRows([{ kind: "uptodate", uid: "1", entity: "X", accepted: [], when: new Date() }]).length === 1;
    // the sheet after a reload: earlier decisions come back from the table
    const before = LOG.length;
    F.setUser({ id: "u1", email: "alex@nlb.gov.sg", user_metadata: { name: "Alex" }, app_metadata: {} });
    await signedIn({ id: "u1", email: "alex@nlb.gov.sg", user_metadata: { name: "Alex" }, app_metadata: {} });
    out.resumed = LOG.length === before && LOG.every(x => DECIDED.has(x.key));
    if (!out.resumed) out.resumedDetail = [before, LOG.length, LOG.map(x => x.key + ":" + x.kind)];
    // the languages decide what is offered: a record held from before, in a language no longer chosen, is given back
    // rather than offered first; a type with nothing in those languages cannot be picked; and one picked anyway sends
    // the reviewer home saying so, where Continue deals any type rather than asking for that one again
    const u1 = { id: "u1", email: "alex@nlb.gov.sg", user_metadata: { name: "Alex" }, app_metadata: {} };
    const zhOnly = CARDS.find(c => cardLangs(c).join() === "zh" && openFor(c) && !HELD.has(c.key));
    out.zhOnlyOpen = !!zhOnly;
    if (zhOnly) {
      F.claims = F.claims.filter(h => h.reviewer !== "u1").concat([{ card_key: zhOnly.key, reviewer: "u1", claimed_at: new Date().toISOString() }]);
      await signedIn(u1);
      act("start"); await settled();
      const heldZh = DEALT === zhOnly.key;
      act("nav", { dataset: { nav: "home" } });
      act("settings"); document.querySelectorAll("#veil .lang input").forEach(x => { x.checked = x.value === "en"; }); act("savelangs"); await tick(20);
      out.otherLanguageGivenBack = heldZh && !F.mine().includes(zhOnly.key) && !DEALT && !stage().includes(esc(gist(nameOf(zhOnly), 40)));
      act("start"); await settled();
      out.emptyTypeNotOffered = [...sel.options].find(o => o.value === "organisations").disabled && !CARDS.some(c => available(c) && groupOf(c) === "organisations");
      sel.value = "organisations"; sel.dispatchEvent(new Event("change")); await settled();
      out.emptyTypeSaysSo = PAGE === "home" && /Nothing under Organisations/.test(stage()) && group === "all";
      act("start"); await settled();
      out.continueAfterEmptyType = F.rpcs.filter(r => r.startsWith("take_next")).pop() === "take_next:all" && group === "all" && (!DEALT || readable(card()));
      act("stopnow"); langs = ["en", "zh"];
    }
    // a test account: looks, holds nothing, saves nothing
    // ...and a test account holds nothing: an old hold of its own, in a language not chosen, is not offered first
    const zk = CARDS.find(c => cardLangs(c).join() === "zh").key;
    F.claims.push({ card_key: zk, reviewer: "u9", claimed_at: new Date(Date.now() - 30 * 86400e3).toISOString() });
    langs = ["en"];
    const nRev = F.reviews.length, nRpc = F.rpcs.length;
    F.setUser({ id: "u9", email: "test@nlb.gov.sg", user_metadata: { name: "Tester" }, app_metadata: { test: true } });
    await signedIn({ id: "u9", email: "test@nlb.gov.sg", user_metadata: { name: "Tester" }, app_metadata: { test: true } });
    out.testHoldsNothing = MINE.size === 0 && !available(cOf(zk)) && !LIST.some(i => CARDS[i].key === zk);
    act("start"); act("keep"); await tick(100);
    out.testWritesNothing = F.reviews.length === nRev && F.rpcs.length === nRpc && /Test account/.test(stage());
    // Undo there too, with nothing written: the record comes back on screen
    const tc = CARDS.find(c => readable(c) && !DECIDED.has(c.key)) || CARDS[0];   // every one is decided by now; any will do
    out.testCardShown = !!tc;
    if (tc) { LIST = [CARDS.indexOf(tc)]; cur = 0; PAGE = "review"; draw(); }
    const tk = (card() || {}).key; act("keep"); await tick(50);
    out.testUndo = /class="notice undo"/.test(stage()) && /Done:/.test(stage());
    act("undo");
    out.testUndoBack = (card() || {}).key === tk && !LOG.some(x => x.key === tk) && F.reviews.length === nRev && F.rpcs.length === nRpc;
    out.testAccountNamed = who().classList.contains("test") && /Test account/.test(who().textContent) && /test@nlb\.gov\.sg/.test(who().textContent);
    out.noDirectWrites = !F.direct;

    // An account made on the sign-in screen: it waits, the admin approves it on their home page, and it can start.
    const suVeil = () => (document.querySelector("#veil") || {}).textContent || "";
    const suType = (vals) => Object.entries(vals).forEach(([id, v]) => { document.querySelector("#" + id).value = v; });
    F.setUser(null); signInPage(); act("signup");
    out.signUpShown = !!document.querySelector("#veil #nm") && !!document.querySelector("#veil #pw2");
    suType({ nm: "New Colleague", em: "new@nlb.gov.sg", pw: "short", pw2: "short" });
    act("dosignup"); await tick();
    out.signUpChecksLength = /at least 8/.test(suVeil()) && document.querySelector("#nm").value === "New Colleague";
    suType({ pw: "long enough", pw2: "long enough" });
    act("dosignup");
    out.signUpWaits = await until(() => /waiting for Ashwin/.test(suVeil()));
    act("checkagain");
    out.stillWaiting = await until(() => /Not approved yet/.test(suVeil()));
    const suId = F.accounts[0].id;
    F.accounts.push({ id: "u99", email: "stranger@example.com", name: "Who", made: new Date().toISOString(), waiting: true });
    const suBoss = { id: "u1", email: "alex@nlb.gov.sg", user_metadata: { name: "Alex" }, app_metadata: { admin: true } };
    F.setUser(suBoss); await signedIn(suBoss);
    out.adminSeesWaiting = await until(() => /2 new accounts are waiting/.test(stage()) && /new@nlb\.gov\.sg/.test(stage()));
    document.querySelector(`[data-act="approve"][data-id="${suId}"]`).click();
    out.adminApproves = await until(() => !F.accounts[0].waiting && /is approved/.test(stage()) && /1 new account is waiting/.test(stage()));
    window.confirm = () => true;
    document.querySelector('[data-act="decline"][data-id="u99"]').click();
    out.adminDeclines = await until(() => F.accounts.length === 1 && !/new account/.test(stage()) && /was declined/.test(stage()));
    // the declined one, still holding a sign-in from before: it is told, and signed out
    const declined = { id: "u99", email: "stranger@example.com", user_metadata: { name: "Who" }, app_metadata: {} };
    F.setUser(declined); me = declined; waitingPage(); act("checkagain");
    out.declinedTold = await until(() => /was declined/.test(suVeil()) && !!document.querySelector("#veil #em"));
    const suFresh = { id: suId, email: "new@nlb.gov.sg", user_metadata: { name: "New Colleague" }, app_metadata: {} };
    F.setUser(suFresh); await signedIn(suFresh);
    out.approvedStarts = !document.querySelector("#veil") && PAGE === "home" && !/new account/.test(stage());
    act("changepw"); suType({ pw: "a new one!", pw2: "a new one!" }); act("dochangepw");
    out.passwordChanged = await until(() => F.passwordSetTo === "a new one!" && /Password changed/.test(stage()));
    // a first visit in this browser: the welcome, then the practice round, which asks the languages; and only the once
    const langsBefore = langs.slice(); langs = null;
    try { localStorage.removeItem("desk2-welcomed"); localStorage.removeItem(PRACTISED); localStorage.removeItem("proto-langs"); } catch (e) {}
    await signedIn(suFresh);
    out.firstVisitWelcomed = !!document.querySelector("#veil .welcome");
    act("closewelcome");
    out.firstVisitPractises = PAGE === "practice" && /Practice 1 of 6/.test(stage()) && /Which languages do you read\?/.test(stage()) && !document.querySelector("#veil");
    act("practiceend");
    out.skippedBeforeLanguagesAsks = PAGE === "home" && !!document.querySelector("#veil .lang");
    act("savelangs"); keepLangs(langsBefore);
    try { localStorage.removeItem("desk2-welcomed"); } catch (e) {}
    await signedIn(suFresh); act("closewelcome");
    out.practiceOnlyOnce = PAGE === "home" && !PRACTICE;
    say("RESULT " + JSON.stringify(out));
  } catch (e) { say("ERROR " + (e && e.stack || e) + "\n" + JSON.stringify(out)); }
})();
