import smtplib
import datetime
import sys
import os
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

# Ensure project root is in path for config imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import config

# Reconfigure stdout to use UTF-8 just in case
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

class EmailSender:
    """
    Sends alert emails to exception approvers.
    All methods fail gracefully if SMTP not configured.
    """

    def __init__(self):
        self.enabled = config.SMTP_ENABLED
        self.host    = config.SMTP_HOST
        self.port    = config.SMTP_PORT
        self.user    = config.SMTP_USER
        self.password= config.SMTP_PASSWORD
        self.from_addr = config.SMTP_FROM

    def _send(self, to_email: str, subject: str,
              html_body: str) -> bool:
        """
        Send one email. Return True on success, False on failure.
        Always wraps in try/except — email failure must NEVER
        crash the alert system.
        """
        if not self.enabled:
            print(f"    [EMAIL DISABLED] Would send to: "
                  f"{to_email} | Subject: {subject}")
            return False
        try:
            msg = MIMEMultipart("alternative")
            msg["Subject"] = subject
            msg["From"]    = self.from_addr
            msg["To"]      = to_email
            msg.attach(MIMEText(html_body, "html"))
            with smtplib.SMTP(self.host, self.port, timeout=5) as srv:
                srv.ehlo()
                srv.starttls()
                srv.login(self.user, self.password)
                srv.sendmail(self.from_addr,
                             [to_email], msg.as_string())
            print(f"    ✓ Email sent to {to_email}")
            return True
        except Exception as e:
            print(f"    ✗ Email failed to {to_email}: {e}")
            return False

    def _approver_to_email(self, approver: str) -> str:
        """
        Convert approver username to email address.
        In real deployment this would query an LDAP/AD.
        For hackathon: append @societe-generale.com
        """
        clean = approver.replace(" ", ".").lower()
        return f"{clean}@societe-generale.com"

    def send_expiry_warning(self, exception: dict) -> bool:
        """
        Send 7-day expiry warning email to approver.

        exception dict keys:
          exception_id, type, approver, requester,
          end_date, risk_level, days_to_expiry
        """
        to_email = self._approver_to_email(
            exception["approver"]
        )
        days = exception.get("days_to_expiry", 7)
        exc_id = exception["exception_id"]
        subject = (
            f"[GRC ALERT] Exception {exc_id} expires "
            f"in {days} day{'s' if days != 1 else ''}"
        )
        html = f"""
        <div style="font-family:Arial,sans-serif;
                    max-width:600px;margin:0 auto">
          <div style="background:#1A1A2E;padding:20px">
            <span style="color:#E30614;font-size:18px;
                         font-weight:bold">
              GRC Exception Manager
            </span>
            <span style="color:#aaa;font-size:12px;
                         margin-left:10px">
              Societe Generale
            </span>
          </div>
          <div style="padding:24px;border:1px solid #eee">
            <h2 style="color:#D32F2F;margin-top:0">
              ⚠️ Exception Expiry Alert
            </h2>
            <p style="color:#333">
              Dear {exception['approver']},
            </p>
            <p style="color:#555">
              The following policy exception requires
              your immediate attention:
            </p>
            <table style="width:100%;border-collapse:collapse;
                          margin:16px 0">
              <tr style="background:#f5f5f5">
                <td style="padding:10px;font-weight:bold;
                           color:#333;width:40%">
                  Exception ID
                </td>
                <td style="padding:10px;
                           font-family:monospace;
                           color:#E30614">
                  {exc_id}
                </td>
              </tr>
              <tr>
                <td style="padding:10px;font-weight:bold;
                           color:#333">Type</td>
                <td style="padding:10px;color:#555">
                  {exception['type'].replace('_',' ').title()}
                </td>
              </tr>
              <tr style="background:#f5f5f5">
                <td style="padding:10px;font-weight:bold;
                           color:#333">Requested By</td>
                <td style="padding:10px;color:#555">
                  {exception['requester']}
                </td>
              </tr>
              <tr>
                <td style="padding:10px;font-weight:bold;
                           color:#333">Expires On</td>
                <td style="padding:10px;color:#D32F2F;
                           font-weight:bold">
                  {exception['end_date']}
                  ({days} day{'s' if days!=1 else ''} remaining)
                </td>
              </tr>
              <tr style="background:#f5f5f5">
                <td style="padding:10px;font-weight:bold;
                           color:#333">Risk Level</td>
                <td style="padding:10px;color:#F57C00;
                           font-weight:bold">
                  {exception['risk_level']}
                </td>
              </tr>
            </table>
            <div style="background:#FFF3E0;border-left:4px
                        solid #F57C00;padding:12px 16px;
                        margin:16px 0">
              <strong style="color:#E65100">Action Required:
              </strong>
              <span style="color:#555">
                Please review and either renew or revoke
                this exception before the expiry date.
              </span>
            </div>
            <p style="color:#888;font-size:12px;
                      margin-top:24px">
              This is an automated alert from the
              GRC Exception Management System.<br>
              Reference Date: {datetime.date.today()}
            </p>
          </div>
        </div>
        """
        return self._send(to_email, subject, html)

    def send_expired_not_revoked(self,
                                 exception: dict) -> bool:
        """
        Send CRITICAL alert for expired-but-active exception.
        """
        to_email = self._approver_to_email(
            exception["approver"]
        )
        exc_id = exception["exception_id"]
        subject = (
            f"[CRITICAL] Exception {exc_id} expired "
            f"but is still ACTIVE — immediate action required"
        )
        html = f"""
        <div style="font-family:Arial,sans-serif;
                    max-width:600px;margin:0 auto">
          <div style="background:#D32F2F;padding:20px">
            <span style="color:white;font-size:18px;
                         font-weight:bold">
              🚨 CRITICAL GRC ALERT
            </span>
          </div>
          <div style="padding:24px;border:1px solid #ffcdd2;
                      background:#fff8f8">
            <h2 style="color:#D32F2F;margin-top:0">
              Exception Expired but Still Active
            </h2>
            <p><strong>Exception {exc_id}</strong> expired
               on <strong style="color:#D32F2F">
               {exception['end_date']}
               </strong> but is still marked ACTIVE.</p>
            <p>This is a compliance violation.
               Please revoke immediately.</p>
            <div style="background:#FFEBEE;
                        border:1px solid #EF9A9A;
                        padding:16px;border-radius:4px;
                        margin:16px 0">
              <strong style="color:#C62828">
                Required Action:
              </strong>
              Log into the GRC Dashboard and click
              "Revoke Exception" for {exc_id} immediately.
            </div>
          </div>
        </div>
        """
        return self._send(to_email, subject, html)

    def send_stalled_review_escalation(self,
                                       exception: dict,
                                       days_stalled: int
                                       ) -> bool:
        """
        Escalate stalled review to manager.
        """
        to_email = self._approver_to_email(
            exception["approver"]
        )
        exc_id = exception["exception_id"]
        subject = (
            f"[ESCALATION] Exception {exc_id} stalled "
            f"in review for {days_stalled} days"
        )
        html = f"""
        <div style="font-family:Arial,sans-serif;
                    max-width:600px;margin:0 auto;
                    padding:24px">
          <h2 style="color:#F57C00">
            ⏳ Review Escalation: {exc_id}
          </h2>
          <p>Exception <strong>{exc_id}</strong> has been
             pending review for
             <strong>{days_stalled} days</strong>
             without a decision.</p>
          <p>Requester: {exception['requester']}</p>
          <p>Please approve or reject this exception
             within 48 hours to avoid further escalation.</p>
        </div>
        """
        return self._send(to_email, subject, html)

    def send_renewal_pending_escalation(self,
                                       exception: dict,
                                       days_stalled: int
                                       ) -> bool:
        """
        Escalate renewal pending > 30 days.
        """
        to_email = self._approver_to_email(
            exception["approver"]
        )
        exc_id = exception["exception_id"]
        subject = (
            f"[ESCALATION] Exception {exc_id} renewal pending "
            f"for > 30 days ({days_stalled} days)"
        )
        html = f"""
        <div style="font-family:Arial,sans-serif;
                    max-width:600px;margin:0 auto;
                    padding:24px">
          <h2 style="color:#F57C00">
            ⏳ Renewal Escalation: {exc_id}
          </h2>
          <p>Exception <strong>{exc_id}</strong> has been
             pending renewal review for
             <strong>{days_stalled} days</strong>
             without a decision.</p>
          <p>Requester: {exception['requester']}</p>
          <p>Please approve or reject this renewal
             within 48 hours to avoid further escalation.</p>
        </div>
        """
        return self._send(to_email, subject, html)

    def send_batch_alerts(self,
                          alerts: list) -> dict:
        """
        Send emails for a list of alert dicts.
        Each alert dict must have:
          alert_type, exception_id, and exception details.

        Calls the correct send method per alert_type.

        Returns:
        {
          "sent": int,
          "failed": int,
          "skipped": int  (email disabled or unknown type)
        }
        """
        sent = failed = skipped = 0
        for alert in alerts:
            atype = alert.get("alert_type","")
            exc   = alert.get("exception", {})
            if not exc:
                skipped += 1
                continue
            
            # If SMTP is disabled, count as skipped and trigger print log
            if not self.enabled:
                try:
                    if atype in ["EXPIRY_WARNING", "EXPIRY_CRITICAL"]:
                        self.send_expiry_warning(exc)
                    elif atype == "EXPIRED_NOT_REVOKED":
                        self.send_expired_not_revoked(exc)
                    elif atype == "STALLED_REVIEW":
                        if exc.get("status") == "RENEWAL_REQUESTED":
                            self.send_renewal_pending_escalation(
                                exc,
                                exc.get("age_days", 30)
                            )
                        else:
                            self.send_stalled_review_escalation(
                                exc,
                                exc.get("age_days", 30)
                            )
                    else:
                        skipped += 1
                        continue
                    skipped += 1
                except Exception as e:
                    print(f"    Email error for {atype}: {e}")
                    failed += 1
                continue

            try:
                if atype == "EXPIRY_WARNING":
                    ok = self.send_expiry_warning(exc)
                elif atype == "EXPIRY_CRITICAL":
                    ok = self.send_expiry_warning(exc)
                elif atype == "EXPIRED_NOT_REVOKED":
                    ok = self.send_expired_not_revoked(exc)
                elif atype == "STALLED_REVIEW":
                        if exc.get("status") == "RENEWAL_REQUESTED":
                            ok = self.send_renewal_pending_escalation(
                                exc,
                                exc.get("age_days", 30)
                            )
                        else:
                            ok = self.send_stalled_review_escalation(
                                exc,
                                exc.get("age_days", 30)
                            )
                else:
                    skipped += 1
                    continue
                if ok:
                    sent += 1
                else:
                    failed += 1
            except Exception as e:
                print(f"    Email error for {atype}: {e}")
                failed += 1
        print(f"\n  Email summary: sent={sent} "
              f"failed={failed} skipped={skipped}")
        return {"sent": sent,
                "failed": failed,
                "skipped": skipped}
