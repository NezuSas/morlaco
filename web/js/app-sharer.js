const LINK = "https://nezusas.github.io/morlaco/web/";

/** Shares the app: the phone's menu; failing that, copies the link; failing that, WhatsApp. */
export class AppSharer {
  #window;

  constructor(win = window) {
    this.#window = win;
  }

  /** Returns true when the link was copied, so the page can say so. */
  async share(message) {
    const { navigator } = this.#window;
    if (navigator.share) {
      try {
        await navigator.share({ title: "Cuenca Hoy", text: message, url: LINK });
      } catch {
        // The person closed the menu: nothing to say.
      }
      return false;
    }
    try {
      await navigator.clipboard.writeText(`${message} ${LINK}`);
      return true;
    } catch {
      this.#window.open(`https://wa.me/?text=${encodeURIComponent(`${message} ${LINK}`)}`, "_blank", "noopener");
      return false;
    }
  }
}
