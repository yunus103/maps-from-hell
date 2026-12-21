import type { L10n } from '../game/types';
import { tx } from '../game/lang';
import { sendFeedback } from '../net/feedback';
import { el } from './hud';
import { openDialog } from './dialog';

const MAX_TEXT = 2000; // the Worker's limit (worker/index.ts)
const MAX_CONTACT = 200;

export const FB = {
  title: { en: 'Feedback', tr: 'Geri bildirim' },
  intro: {
    en: 'A bug, an idea, a complaint: write it down. We read every one.',
    tr: 'Hata, fikir, şikâyet: ne varsa yaz. Hepsini okuyoruz.',
  },
  text: { en: 'Your message', tr: 'Mesajın' },
  text_ph: { en: 'What happened? Where?', tr: 'Ne oldu? Nerede?' },
  contact: { en: 'Contact (optional)', tr: 'İletişim (isteğe bağlı)' },
  contact_ph: { en: 'E-mail or Instagram', tr: 'E-posta ya da Instagram' },
  contact_note: { en: 'Only used to answer you.', tr: 'Sadece sana cevap vermek için.' },
  send: { en: 'Send', tr: 'Gönder' },
  sending: { en: 'Sending…', tr: 'Gönderiliyor…' },
  failed: {
    en: "Couldn't send it. Check your connection and try again.",
    tr: 'Gönderilemedi. Bağlantını kontrol edip tekrar dene.',
  },
  thanks: { en: 'Thanks!', tr: 'Teşekkürler!' },
  thanks_body: { en: 'Your message reached us.', tr: 'Mesajın bize ulaştı.' },
  done: { en: 'Back', tr: 'Geri dön' },
} satisfies Record<string, L10n>;

// What the player typed survives closing the dialog (a stray tap outside it), until it is sent.
const draft = { text: '', contact: '' };

export function openFeedback(host: HTMLElement, opener?: HTMLElement | null) {
  const d = openDialog(host, { cls: 'dlg-feedback', title: FB.title, opener });
  const form = el('form', 'fb-form', d.body);
  form.noValidate = true;
  el('p', 'fb-intro', form, tx(FB.intro));

  const textLabel = el('label', 'fb-field fb-field-text', form);
  el('span', 'fb-label', textLabel, tx(FB.text));
  const text = el('textarea', 'fb-text', textLabel);
  text.maxLength = MAX_TEXT;
  text.rows = 5;
  text.placeholder = tx(FB.text_ph);
  text.value = draft.text;
  const count = el('span', 'fb-count num', textLabel);

  const contactLabel = el('label', 'fb-field', form);
  el('span', 'fb-label', contactLabel, tx(FB.contact));
  const contact = el('input', 'fb-contact', contactLabel);
  contact.type = 'text';
  contact.maxLength = MAX_CONTACT;
  contact.autocomplete = 'email';
  contact.placeholder = tx(FB.contact_ph);
  contact.value = draft.contact;
  el('span', 'fb-note', contactLabel, tx(FB.contact_note));

  const status = el('p', 'fb-status', form);
  status.setAttribute('role', 'status');
  const send = el('button', 'btn btn-primary fb-send', form);
  send.type = 'submit';
  const sendLabel = el('span', 'btn-label', send, tx(FB.send));

  let sending = false;
  const sync = () => {
    count.textContent = `${text.value.length}/${MAX_TEXT}`;
    send.disabled = sending || text.value.trim() === '';
  };
  text.oninput = () => {
    draft.text = text.value;
    sync();
  };
  contact.oninput = () => (draft.contact = contact.value);
  sync();

  form.onsubmit = async (e) => {
    e.preventDefault();
    if (send.disabled) return;
    sending = true;
    sync();
    form.classList.add('sending');
    sendLabel.textContent = tx(FB.sending);
    status.textContent = '';
    status.classList.remove('bad');
    const ok = await sendFeedback({ text: text.value.trim(), contact: contact.value.trim() || undefined });
    sending = false;
    form.classList.remove('sending');
    sendLabel.textContent = tx(FB.send);
    sync();
    if (ok) {
      draft.text = '';
      draft.contact = '';
    }
    if (!d.wrap.isConnected) return;
    if (!ok) {
      status.textContent = tx(FB.failed);
      status.classList.add('bad');
      return;
    }
    d.body.textContent = '';
    const thanks = el('div', 'fb-thanks', d.body);
    el('div', 'fb-thanks-title', thanks, tx(FB.thanks));
    el('p', 'fb-thanks-body', thanks, tx(FB.thanks_body));
    const back = el('button', 'btn btn-secondary fb-done', thanks);
    back.type = 'button';
    el('span', 'btn-label', back, tx(FB.done));
    back.onclick = d.close;
    back.focus({ preventScroll: true });
  };

  // A phone keyboard would jump up over the form the moment it opens: there the player taps the field themselves.
  if (!document.documentElement.classList.contains('is-touch')) text.focus({ preventScroll: true });
}
