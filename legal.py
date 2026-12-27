"""The privacy notice, terms and contact pages. Plain English drafts: have a solicitor read them before you take any money.
Edit the details in SITE (build.py): owner, owner_full, email."""

UPDATED = "27 December 2026"


def who(site):
    name = site.get("legal_name") or "John"
    return "{}, trading as {}".format(name, site["owner"]) if site.get("owner") else name


def contact_lines(site):
    bits = []
    if site.get("email"):
        bits.append('by email at <a href="mailto:{0}">{0}</a>'.format(site["email"]))
    for label, url in site["social"]:
        bits.append('on <a href="{}" rel="noopener noreferrer">{}</a>'.format(url, label))
    return ", or ".join(bits)


def details(site):
    items = ["<li>Trading name: {}</li>".format(site["owner"])] if site.get("owner") else []
    items.append("<li>Run by: {}</li>".format(site.get("legal_name") or "John"))
    items.append("<li>Based in: {}Ireland</li>".format((site["address"] + ", ") if site.get("address") else ""))
    if site.get("email"):
        items.append('<li>Email: <a href="mailto:{0}">{0}</a></li>'.format(site["email"]))
    if site.get("cro"):
        items.append("<li>Business name registration number: {}</li>".format(site["cro"]))
    if site.get("vat"):
        items.append("<li>VAT number: {}</li>".format(site["vat"]))
    return "\n".join(items)


def privacy(site):
    return """<p class="legal-date">Last updated {updated}</p>
<p>This notice explains what johnplusnews does with your information. We keep it short and plain on purpose.</p>

<h2>Who we are</h2>
<p>johnplusnews is run by {who} in Ireland. We are the controller of the personal information described here. You can reach us on the <a href="/contact/">contact page</a>.</p>

<h2>What we collect</h2>
<p>Every article is free to read without an account. An account is optional. If you create one, we collect:</p>
<ul>
<li>your name and email address;</li>
<li>your password, which is handled by our sign-in provider and stored in scrambled form, so we cannot read it;</li>
<li>the words and phrases you highlight, with the sentence each one came from;</li>
<li>which articles you have opened or finished, and the level you read;</li>
<li>the words you look up: when you open a definition for a word, we record the word, the article and level, and the time;</li>
<li>your preferences: reading font, level and timer length.</li>
</ul>
<p>Without an account, your highlights and preferences stay in your own browser and are not sent to us.</p>

<h2>Anonymous counts</h2>
<p>To see which stories and exercises are useful, the site counts what happens on each article page, for every reader, with or without an account: a story opened and at which level, a story read to the end, the score on an exercise the first time you check it, and a worksheet downloaded. Each count records only the article, the level, the exercise and score, whether the screen is a phone or a computer, and the time. It holds no name, email, account or internet address, and nothing that links one count to another or to you.</p>
<p>Under each article you can rate it from 1 to 5 stars and leave a note for John. We store the stars, the note, the article, the level, whether the screen is a phone or a computer, and the time. Like the counts, it holds no name, email, account or internet address. Only John can read the notes. Once an article has a few ratings, the average number of stars and how many people rated it are shown on the article. Please don't put your name or other personal details in a note.</p>
<p>We also use GoatCounter to count visits to each page. It does not use cookies or store your internet address, and it shows us totals only: how many visits, which pages, which site sent the visitor, the country, and the type of browser and device.</p>

<h2>Why we use it</h2>
<p>To run your account and give you the features you asked for: saving words, remembering your place, and sending sign-in and password emails. We do not use your information for advertising and we do not sell it.</p>

<h2>Who can see it</h2>
<p>Your teacher, who runs this site, can see your name, email, the date you joined, when you were last active, your saved words, the words you have looked up, and which articles you have opened or finished. This is the point of the student view. Nobody else can see it. The sign-up form tells you this before you create an account.</p>

<h2>Cookies and similar storage</h2>
<p>We do not use advertising or tracking cookies. The anonymous counts above use no cookies and store nothing on your device. When you rate an article, your browser remembers that you rated it, so you are not asked again. The site stores a small amount of information in your browser that it needs to work: your sign-in, your highlights, the stories you save and your preferences. This is strictly necessary for the features you use, so we do not show a cookie banner. You can clear it at any time in your browser settings, or by signing out.</p>

<h2>Services we use</h2>
<ul>
<li>GitHub Pages hosts the website. Like any host, it receives your internet address when you load a page.</li>
<li>Supabase provides the database and sign-in for accounts, and stores the anonymous counts, ratings and notes.</li>
<li>GoatCounter counts page visits, without cookies.</li>
<li>Resend delivers the emails we send you.</li>
<li>johnplusdictionary.com, another site run by the same person, supplies the definitions. When you open a definition, the word or phrase is sent to it, together with your internet address, as with any website. Nothing else about you is sent.</li>
</ul>
<p>The fonts are hosted on this site, so your device does not contact Google. Some of these providers are based outside Ireland. We choose providers that publish their own data protection terms.</p>

<h2>How long we keep it</h2>
<p>Anonymous counts, ratings and notes are kept for as long as they are useful; they cannot be linked to you, so they cannot be deleted for one person. Account information is kept for as long as you have an account. If you delete your account, your account information, saved words, look-ups and progress are deleted from our live database. Copies may remain in provider backups for a short time.</p>

<h2>Your rights</h2>
<p>You can ask to see your information, correct it, take a copy, or have it deleted. You can delete your account yourself on the Your account page. For anything else, <a href="/contact/">contact us</a>. If you are unhappy with how we handle your information, you can complain to the Data Protection Commission at <a href="https://www.dataprotection.ie" rel="noopener noreferrer">dataprotection.ie</a>.</p>

<h2>Children</h2>
<p>johnplusnews is written for adult learners. If you are under 16, please ask a parent or guardian before creating an account.</p>

<h2>Changes</h2>
<p>If we change this notice we will update the date at the top.</p>
""".format(updated=UPDATED, who=who(site))


def terms(site):
    return """<p class="legal-date">Last updated {updated}</p>
<p>By using johnplusnews you agree to these terms. They are short because we want you to read them.</p>

<h2>What johnplusnews is</h2>
<p>johnplusnews is a news site for English learners, run by {who} in Ireland. Each article is an original educational feature written for learners at three levels. Articles are written with AI assistance and edited before publication. They are based on published reporting, and each article links to its main source where one exists.</p>

<h2>Not news reporting or advice</h2>
<p>The articles are for learning English. They are not professional news, legal, medical or financial advice. We check facts and correct mistakes, but errors can happen and some stories change quickly. If you spot one, tell us on the <a href="/contact/">contact page</a>.</p>

<h2>Accounts</h2>
<ul>
<li>You need an email address. Give accurate details and keep your password private.</li>
<li>You can delete your account at any time from the Your account page.</li>
<li>Please do not misuse the site: no attempts to break it, overload it, or collect other people's information.</li>
<li>We may close an account that is misused.</li>
</ul>

<h2>Using the articles</h2>
<p>You can read, highlight, print and use the articles for your own learning and in your own classes. Please do not copy the site, republish the articles, or collect them in bulk without asking first. Pictures are credited under their own licences where they have one.</p>

<h2>Links to other sites</h2>
<p>Articles link to sources and other sites. We are not responsible for what those sites say or do.</p>

<h2>Availability</h2>
<p>We aim to keep the site running but cannot promise it will always be available or error free. We may change or remove content and features.</p>

<h2>Our responsibility</h2>
<p>Nothing in these terms limits any right you have as a consumer, or any liability that cannot be limited by law. Beyond that, we are not responsible for losses that come from using the site, including from relying on an article.</p>

<h2>Changes and law</h2>
<p>We may update these terms and will change the date above when we do. Irish law applies, and the Irish courts can decide any dispute.</p>
""".format(updated=UPDATED, who=who(site))


def contact(site):
    lines = contact_lines(site)
    how = "You can reach us {}.".format(lines) if lines else "Contact details are coming soon."
    return """<p>{how}</p>

<h2>Spotted a mistake?</h2>
<p>Please tell us. Say which article it is and what looks wrong, and a link to a better source if you have one. We check every report, fix real errors, and add the date of the correction at the bottom of the article.</p>

<h2>Copyright and picture concerns</h2>
<p>If you own something on this site and think we have used it wrongly, contact us with the page address and what you own. We will look at it promptly and remove or fix it if you are right.</p>

<h2>Who runs this site</h2>
<ul>
{details}
</ul>

<h2>Your information</h2>
<p>To ask about your account or your information, see the <a href="/privacy/">privacy notice</a>.</p>
""".format(how=how, details=details(site))
