import html
from html.parser import HTMLParser
import ipaddress
import re
import socket
from typing import Dict, List, Optional, Tuple
from urllib.parse import urljoin, urlparse

import httpx

FREE_WEBMAIL_DOMAINS = {
    "gmail.com",
    "yahoo.com",
    "yahoo.co.uk",
    "hotmail.com",
    "outlook.com",
    "live.com",
    "msn.com",
    "aol.com",
    "icloud.com",
    "mail.com",
    "gmx.com",
    "ymail.com",
    "protonmail.com",
    "proton.me",
}

URL_SHORTENER_DOMAINS = {
    "bit.ly",
    "tinyurl.com",
    "t.co",
    "rb.gy",
    "cutt.ly",
    "is.gd",
    "shorturl.at",
    "ow.ly",
    "tiny.cc",
    "rebrand.ly",
    "lnkd.in",
}

HIGH_RISK_TLDS = {
    "xyz",
    "top",
    "click",
    "buzz",
    "work",
    "loan",
    "gq",
    "tk",
    "ml",
    "cf",
    "ga",
    "vip",
    "icu",
    "shop",
    "monster",
    "live",
    "sbs",
    "cfd",
}

KNOWN_JOB_PLATFORMS = {
    "linkedin.com",
    "indeed.com",
    "glassdoor.com",
    "greenhouse.io",
    "lever.co",
    "myworkdayjobs.com",
    "workday.com",
    "ashbyhq.com",
    "smartrecruiters.com",
    "bamboohr.com",
    "icims.com",
    "jobvite.com",
    "wellfound.com",
    "monster.com",
    "ziprecruiter.com",
}

IMPERSONATED_BRANDS = {
    "amazon",
    "google",
    "microsoft",
    "meta",
    "apple",
    "netflix",
    "indeed",
    "linkedin",
    "randstad",
    "adecco",
    "kellyservices",
    "robert-half",
    "roberthalf",
    "manpower",
    "fedex",
    "ups",
    "dhl",
    "walmart",
    "target",
    "paypal",
    "stripe",
}

EMAIL_REGEX = re.compile(r"\b([A-Za-z0-9._%+-]+@([A-Za-z0-9.-]+\.[A-Za-z]{2,}))\b")
URL_REGEX = re.compile(r"https?://[^\s<>()\"']+|www\.[^\s<>()\"']+", re.IGNORECASE)

# Channel-specific scam pattern rules (transparently reported alongside the EMSCAD ML score)
CHANNEL_PATTERNS = [
    {
        "name": "Upfront Check / Equipment Purchase Scheme",
        "regex": re.compile(
            r"\b(send(?:ing)? (?:you )?(?:a )?(?:company |certified |cashier'?s )?check|"
            r"check to (?:purchase|buy)|approved vendor|designated supplier|purchase your (?:laptop|macbook|equipment))\b",
            re.IGNORECASE,
        ),
        "weight": 0.42,
        "severity": "high",
        "detail": "Mentions sending a check or requiring equipment purchase through a specific vendor—one of the most common fake-check employment scams.",
    },
    {
        "name": "Off-Platform Encrypted Chat Redirect",
        "regex": re.compile(
            r"\b(whatsapp|telegram|signal app|reach out on whatsapp|contact .* whatsapp|t\.me/|wa\.me/)\b",
            re.IGNORECASE,
        ),
        "weight": 0.34,
        "severity": "high",
        "detail": "Directs the candidate to WhatsApp, Telegram, or Signal. Fraudsters routinely move recruitment conversations to encrypted personal messaging apps.",
    },
    {
        "name": "Task / Daily Commission / Crypto Lure",
        "regex": re.compile(
            r"\b(usdt|crypto(?:currency)?|daily (?:salary|payout|commission)|"
            r"earn \$?\d{2,4}\s*(?:-\s*\$?\d{2,4})?\s*(?:per day|/day|a day|daily)|"
            r"app optimization|product rating|youtube likes|tiktok likes|recharge account)\b",
            re.IGNORECASE,
        ),
        "weight": 0.40,
        "severity": "high",
        "detail": "Matches modern 'task/commission' or cryptocurrency recruitment scam phrasing promising high daily payouts for simple online actions.",
    },
    {
        "name": "No-Interview / No-Experience Immediate Hire",
        "regex": re.compile(
            r"\b(no interview (?:needed|required|necessary)|hire[d]? immediately without interview|"
            r"no experience (?:needed|required|necessary).{0,40}\$\d+|instant hiring|urgent hiring today)\b",
            re.IGNORECASE,
        ),
        "weight": 0.24,
        "severity": "moderate",
        "detail": "Promises immediate hiring or high pay without standard interviews or qualifications.",
    },
    {
        "name": "Personal Banking / Wire Transfer / Money-Mule Request",
        "regex": re.compile(
            r"\b(process (?:client )?(?:wire transfers|payments|money orders)|"
            r"receive (?:and forward )?(?:funds|wire transfers)|valid bank account to process|"
            r"ssn|social security number|passport copy|routing number|upfront fee|registration fee|training fee)\b",
            re.IGNORECASE,
        ),
        "weight": 0.38,
        "severity": "high",
        "detail": "Requests sensitive financial/ID details early, upfront fees, or using a personal bank account to move funds (money-mule indicator).",
    },
    {
        "name": "Unsolicited Recruiter SMS / Cold Text Template",
        "regex": re.compile(
            r"\b(i'?m a recruiter (?:from|at|with)|we found your (?:resume|number|profile)|"
            r"must be (?:at least )?(?:2[0-5]|18) years old|reply ['\"]?yes['\"]? to|can i share (?:the )?job details)\b",
            re.IGNORECASE,
        ),
        "weight": 0.30,
        "severity": "high",
        "detail": "Matches mass-blast cold SMS recruitment templates ('I'm a recruiter from...', 'Can I share details?', age threshold checks).",
    },
]


class _SafeHTMLTextExtractor(HTMLParser):
    """Inert HTML-to-text parser that strips script/style/noscript blocks without executing anything."""

    SKIP_TAGS = {"script", "style", "noscript", "svg", "head", "nav", "footer"}

    def __init__(self) -> None:
        super().__init__()
        self._skip_depth = 0
        self._in_title = False
        self.title_parts: List[str] = []
        self.text_parts: List[str] = []
        self.meta_description: str = ""

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        t = tag.lower()
        if t == "title":
            self._in_title = True
        elif t == "meta":
            attr_map = {k.lower(): (v or "") for k, v in attrs}
            name = (attr_map.get("name") or attr_map.get("property") or "").lower()
            if name in {"description", "og:description", "og:title"} and attr_map.get("content"):
                self.meta_description += " " + attr_map["content"]
        elif t in self.SKIP_TAGS:
            self._skip_depth += 1

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t == "title":
            self._in_title = False
        elif t in self.SKIP_TAGS and self._skip_depth > 0:
            self._skip_depth -= 1

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title_parts.append(data)
        elif self._skip_depth == 0:
            cleaned = data.strip()
            if cleaned:
                self.text_parts.append(cleaned)

    def get_extracted(self) -> Tuple[str, str]:
        title = re.sub(r"\s+", " ", " ".join(self.title_parts)).strip()
        body = re.sub(r"\s+", " ", (self.meta_description + " " + " ".join(self.text_parts))).strip()
        return html.unescape(title)[:200], html.unescape(body)[:18000]


def _is_public_ip_hostname(hostname: str) -> bool:
    """Resolve hostname and block private, loopback, link-local, multicast, or reserved IPs (SSRF defense)."""
    if not hostname:
        return False
    lower = hostname.lower().strip(".")
    if lower in {"localhost", "0.0.0.0"} or lower.endswith(".local") or lower.endswith(".internal"):
        return False

    try:
        addr_infos = socket.getaddrinfo(lower, None)
    except socket.gaierror:
        return False

    if not addr_infos:
        return False

    for info in addr_infos:
        ip_str = info[4][0]
        try:
            ip_obj = ipaddress.ip_address(ip_str)
        except ValueError:
            return False
        if (
            ip_obj.is_private
            or ip_obj.is_loopback
            or ip_obj.is_link_local
            or ip_obj.is_multicast
            or ip_obj.is_reserved
            or ip_obj.is_unspecified
        ):
            return False

    return True


def analyze_url_forensics(url: str) -> Tuple[float, List[dict], dict]:
    """
    Evaluate URL & domain structure for phishing, shorteners, high-risk TLDs,
    brand impersonation, and HTTPS usage. Returns (risk_boost, indicators, url_meta).
    """
    parsed = urlparse(url)
    scheme = (parsed.scheme or "https").lower()
    hostname = (parsed.hostname or "").lower().strip(".")
    root_host = hostname[4:] if hostname.startswith("www.") else hostname
    parts = root_host.split(".")
    tld = parts[-1] if len(parts) >= 2 else ""

    risk_boost = 0.0
    indicators: List[dict] = []

    is_known_platform = any(
        root_host == plat or root_host.endswith(f".{plat}") for plat in KNOWN_JOB_PLATFORMS
    )

    if scheme == "http":
        risk_boost += 0.12
        indicators.append(
            {
                "category": "Link Security Signal",
                "severity": "moderate",
                "title": "Unencrypted HTTP Job Link",
                "detail": f"The link ({root_host}) uses plain http:// instead of encrypted https://. Legitimate hiring portals virtually always enforce HTTPS.",
                "basis": "submission_context",
            }
        )

    if root_host in URL_SHORTENER_DOMAINS:
        risk_boost += 0.28
        indicators.append(
            {
                "category": "Link Obfuscation Signal",
                "severity": "high",
                "title": f"Masked Shortened URL ({root_host})",
                "detail": "The job link uses a URL shortener that hides the true destination domain—a frequent tactic in SMS and email recruitment phishing.",
                "basis": "submission_context",
            }
        )

    if tld in HIGH_RISK_TLDS:
        risk_boost += 0.26
        indicators.append(
            {
                "category": "Domain Reputation Signal",
                "severity": "high",
                "title": f"High-Abuse Top-Level Domain (.{tld})",
                "detail": f"The domain '{root_host}' uses the '.{tld}' TLD, which has a disproportionately high incidence of disposable recruitment and task-scam sites.",
                "basis": "submission_context",
            }
        )

    if "xn--" in root_host:
        risk_boost += 0.30
        indicators.append(
            {
                "category": "Homograph Phishing Signal",
                "severity": "high",
                "title": "Punycode / Lookalike Domain Detected",
                "detail": "The domain uses internationalized Punycode ('xn--'), which attackers often use to visually impersonate well-known company domains.",
                "basis": "submission_context",
            }
        )

    # Check brand impersonation (e.g., amazon-jobs-apply.com, indeed-vip-work.org)
    if not is_known_platform:
        domain_body = ".".join(parts[:-1]) if len(parts) >= 2 else root_host
        for brand in IMPERSONATED_BRANDS:
            if brand in domain_body and root_host not in {f"{brand}.com", f"{brand}.org", f"{brand}.net", f"{brand}.jobs", f"{brand}.careers"}:
                if not root_host.endswith(f".{brand}.com") and not root_host.endswith(f".{brand}.jobs"):
                    risk_boost += 0.35
                    indicators.append(
                        {
                            "category": "Brand Impersonation Signal",
                            "severity": "high",
                            "title": f'Possible Lookalike Domain Mentioning "{brand.capitalize()}" ({root_host})',
                            "detail": f'The domain contains "{brand}" but does not match the official {brand}.com corporate domain—strongly indicative of a spoofed recruiting portal.',
                            "basis": "submission_context",
                        }
                    )
                    break

    hyphen_count = root_host.count("-")
    if hyphen_count >= 2 and not is_known_platform:
        risk_boost += 0.14
        indicators.append(
            {
                "category": "Domain Structure Signal",
                "severity": "moderate",
                "title": f"Multi-Hyphenated Domain ({root_host})",
                "detail": "Domains combining multiple hyphens (e.g., 'company-careers-portal.com') are commonly registered for short-lived phishing campaigns.",
                "basis": "submission_context",
            }
        )

    meta = {
        "hostname": root_host,
        "is_known_platform": is_known_platform,
        "scheme": scheme,
    }
    return min(risk_boost, 0.72), indicators, meta


def safe_fetch_job_link_text(url: str) -> dict:
    """
    Safely perform a read-only static HTTP GET for public job posting text.
    - Blocks private/loopback/internal IPs (SSRF protection) on initial URL and redirects.
    - Never executes JavaScript, cookies, or active content.
    - Gracefully falls back if a site blocks automated reads (403/999/CAPTCHA/login wall)
      without ever attempting to bypass access controls.
    """
    current_url = url
    max_redirects = 2
    max_bytes = 250_000

    headers = {
        "User-Agent": "JobShieldSafetyPreview/1.0 (+Read-Only-Static-Text)",
        "Accept": "text/html,text/plain;q=0.9",
    }

    for _ in range(max_redirects + 1):
        parsed = urlparse(current_url)
        if parsed.scheme.lower() not in {"http", "https"}:
            return {"fetched": False, "reason": "Unsupported URL scheme."}
        if parsed.port not in (None, 80, 443):
            return {"fetched": False, "reason": "Non-standard port blocked for security."}
        if not _is_public_ip_hostname(parsed.hostname or ""):
            return {"fetched": False, "reason": "Domain could not be resolved to a public IP address."}

        try:
            with httpx.Client(timeout=5.5, follow_redirects=False, headers=headers) as client:
                with client.stream("GET", current_url) as resp:
                    if resp.status_code in {301, 302, 303, 307, 308}:
                        loc = resp.headers.get("location")
                        if not loc:
                            return {"fetched": False, "reason": "Redirect without target location."}
                        current_url = urljoin(current_url, loc)
                        continue

                    if resp.status_code != 200:
                        return {
                            "fetched": False,
                            "reason": f"Remote page returned HTTP {resp.status_code} (login wall or bot protection). Analyzed URL structure directly.",
                        }

                    ctype = (resp.headers.get("content-type") or "").lower()
                    if "text/html" not in ctype and "text/plain" not in ctype:
                        return {
                            "fetched": False,
                            "reason": "URL does not point to an HTML/text job page. Analyzed URL structure directly.",
                        }

                    chunks: List[bytes] = []
                    total = 0
                    for chunk in resp.iter_bytes():
                        chunks.append(chunk)
                        total += len(chunk)
                        if total >= max_bytes:
                            break
                    raw_html = b"".join(chunks).decode("utf-8", errors="replace")
        except Exception:
            return {
                "fetched": False,
                "reason": "Remote page could not be reached within timeout. Analyzed URL structure directly.",
            }

        extractor = _SafeHTMLTextExtractor()
        try:
            extractor.feed(raw_html)
        except Exception:
            return {"fetched": False, "reason": "Unable to parse static HTML text."}

        title, body = extractor.get_extracted()
        # Detect empty JS-only shell or anti-bot gate without attempting any bypass
        lower_body = body.lower()
        if (
            len(body.split()) < 25
            or "verify you are human" in lower_body
            or "enable javascript and cookies" in lower_body
            or "captcha" in lower_body
        ):
            return {
                "fetched": False,
                "title": title,
                "reason": "Site requires interactive browser login or anti-bot verification. Analyzed URL structure only (paste the job text below for full content analysis).",
            }

        return {
            "fetched": True,
            "final_url": current_url,
            "title": title,
            "body": body,
            "reason": "Extracted public static page text safely.",
        }

    return {"fetched": False, "reason": "Too many URL redirects. Analyzed URL structure directly."}


def evaluate_channel_signals(
    source_type: str,
    raw_content: str,
    sender_email: Optional[str] = None,
    target_url: Optional[str] = None,
) -> dict:
    """
    Scan copied email, SMS/chat text, or job link for channel-specific scam signals.
    Returns risk_boost, suspicious_indicators, extracted_emails, extracted_urls, and inferred title/company.
    """
    risk_boost = 0.0
    indicators: List[dict] = []

    # 1. Match linguistic scam patterns across email / text message / scraped link text
    for rule in CHANNEL_PATTERNS:
        if raw_content and rule["regex"].search(raw_content):
            risk_boost += rule["weight"]
            indicators.append(
                {
                    "category": f"{source_type.capitalize()} Scam Signal",
                    "severity": rule["severity"],
                    "title": rule["name"],
                    "detail": rule["detail"],
                    "basis": "submission_context",
                }
            )

    # 2. Extract embedded emails and URLs inside pasted email / SMS text
    found_emails = [m[0].lower() for m in EMAIL_REGEX.findall(raw_content or "")]
    if sender_email:
        found_emails.insert(0, sender_email.lower())
    # Deduplicate preserving order
    seen_e = set()
    unique_emails = [e for e in found_emails if not (e in seen_e or seen_e.add(e))]

    for em in unique_emails[:2]:
        domain = em.split("@", 1)[-1]
        if domain in FREE_WEBMAIL_DOMAINS:
            risk_boost += 0.16 if source_type in {"email", "message"} else 0.08
            indicators.append(
                {
                    "category": "Sender Identity Signal",
                    "severity": "moderate",
                    "title": f"Recruiter Contact Uses Free Webmail ({em})",
                    "detail": f"The message uses a free @{domain} account rather than a verified corporate domain.",
                    "basis": "submission_context",
                }
            )
            break

    found_urls = URL_REGEX.findall(raw_content or "")
    normalized_urls = []
    for u in found_urls:
        u_clean = u.rstrip(".,;:!?)")
        if not u_clean.lower().startswith(("http://", "https://")):
            u_clean = f"https://{u_clean}"
        normalized_urls.append(u_clean)
    if target_url:
        normalized_urls.insert(0, target_url)

    seen_u = set()
    unique_urls = [u for u in normalized_urls if not (u in seen_u or seen_u.add(u))]

    url_meta_summary = None
    for u in unique_urls[:3]:
        u_boost, u_inds, u_meta = analyze_url_forensics(u)
        if url_meta_summary is None:
            url_meta_summary = u_meta
        risk_boost += u_boost
        indicators.extend(u_inds)

    return {
        "risk_boost": min(risk_boost, 0.88),
        "indicators": indicators,
        "extracted_emails": unique_emails,
        "extracted_urls": unique_urls,
        "primary_url_meta": url_meta_summary,
    }


def infer_title_and_company(
    source_type: str,
    raw_text: str,
    explicit_title: Optional[str] = None,
    explicit_company: Optional[str] = None,
    fetched_title: Optional[str] = None,
    url_hostname: Optional[str] = None,
) -> Tuple[str, str]:
    """Infer a concise display title and company label when the user pastes raw email, message, or link."""
    if explicit_title and explicit_title.strip():
        title = explicit_title.strip()
    elif fetched_title and fetched_title.strip():
        title = fetched_title.strip()[:120]
    else:
        # Check for Subject: line in pasted email
        subj_match = re.search(r"^\s*subject\s*:\s*(.+)$", raw_text or "", re.IGNORECASE | re.MULTILINE)
        if subj_match:
            title = subj_match.group(1).strip()[:120]
        else:
            first_line = ""
            for line in (raw_text or "").splitlines():
                stripped = line.strip()
                if len(stripped) >= 4:
                    first_line = stripped
                    break
            if first_line:
                title = (first_line[:75] + "...") if len(first_line) > 78 else first_line
            elif source_type == "link" and url_hostname:
                title = f"Job Link Check ({url_hostname})"
            else:
                title = f"Pasted {source_type.capitalize()} Check"

    if explicit_company and explicit_company.strip():
        company = explicit_company.strip()
    elif url_hostname:
        company = url_hostname
    else:
        # Try light extraction like "recruiter from <Company>" or "at <Company>"
        comp_match = re.search(
            r"\b(?:recruiter (?:from|at|with)|hiring at|position at|opportunity with)\s+([A-Z][A-Za-z0-9&., -]{1,35})",
            raw_text or "",
        )
        if comp_match:
            company = comp_match.group(1).strip(" .,;-")
        else:
            label_map = {
                "email": "From Pasted Email",
                "message": "From Pasted Message",
                "link": "From Submitted Link",
            }
            company = label_map.get(source_type, "Unspecified Source")

    return title[:200], company[:200]
