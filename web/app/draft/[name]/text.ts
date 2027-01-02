// Draft wording. Every statement of fact here describes what the code does today: change them together.
type Draft = { title: string; sections: { heading: string; text: string[]; open?: string[] }[] };

export const DRAFTS: Record<string, Draft> = {
  terms: {
    title: "Terms of Service",
    sections: [
      {
        heading: "What we sell",
        text: [
          "You send a photo of a piece of jewelry and its size. We make a 3D design from it and show you pictures of that design.",
          "If you like it, you pay once, US$20 for one design, and receive the files a gold factory works from. You see the pictures before you pay. The files are released only after payment.",
          "We sell a design file, not jewelry. Your factory casts and finishes the piece.",
        ],
        open: ["Who is the seller: legal name, address, country and tax registration.", "Which country's law applies, and where disputes are heard.", "Minimum age.", "Whether prices include tax."],
      },
      {
        heading: "Your photo and your rights to it",
        text: ["You confirm that you may use the photo you send, and that you are allowed to have the piece made. If it copies a protected or branded design, you go ahead at your own risk."],
        open: ["How a rights holder reports a copy, and what we do then.", "Who owns the design and its files after payment, and whether we may reuse or show them."],
      },
      {
        heading: "Changes and weights",
        text: ["Before paying you may ask for changes, up to five rounds for one design. Where we cannot make a change, we say so. Weights are calculated from the 3D model; a cast piece can differ with the alloy and the factory."],
        open: ["The weight difference we accept responsibility for, if any."],
      },
      {
        heading: "If something is wrong",
        text: ["If your factory has a casting problem, report it from your design's page. We check the files again."],
        open: ["Refunds: when, within how many days, and how.", "Limit of liability, including for lost gold or factory costs."],
      },
      {
        heading: "Limits",
        text: ["We may limit how many designs one visitor starts in a day. A photo too unclear to work from is the only reason we ask for another one."],
      },
    ],
  },
  privacy: {
    title: "Privacy Policy",
    sections: [
      {
        heading: "What we keep",
        text: [
          "Your photo, the size and choices you give, your change requests, the design and its files.",
          "Your email address, only if you enter one, to send you news of your design.",
          "If you report a casting problem: your words and photos.",
          "A scrambled form of your network address, to count designs per day. We do not keep the address itself.",
          "Payment is taken by Stripe on its own page. We never receive your card number.",
          "The site's own pages set no advertising or analytics cookies.",
        ],
        open: ["The legal basis for each, and the contact for privacy requests."],
      },
      {
        heading: "Your design link",
        text: ["There is no account. Anyone who has your design's link can see it, and can download the files once paid. Keep the link private."],
      },
      {
        heading: "Who else handles it",
        text: [
          "Vercel hosts the site and stores the files. Stripe takes payments. Resend sends email.",
          "The design work runs on GitHub's machines. Anthropic's model reads and checks the photo and pictures, and Tripo makes 3D shapes and picture versions from them.",
          // NOT TO BE PUBLISHED until the shape reading from the photo is switched on (founder ledger #102).
          "Your photo may be sent to Google to read the shape of the piece, for making it. On its paid service Google does not use it, or its answers, to improve its products, and processes them under its data processing terms.",
          "Google logs them for a limited time, only to detect misuse and to meet legal duties. It may store or cache them briefly in any country where it or its agents have facilities.",
          "Alerts to our team carry a reference code, not your photo or email.",
        ],
        open: ["Data processing agreements with each of them, and the countries the data goes to.", "What Anthropic and Tripo may keep, and whether they may train on it.", "Google: confirm at switch-on that the key's project is on active billing; without it the statements above do not hold."],
      },
      {
        heading: "Your rights",
        text: ["You may ask what we hold about you, ask for it to be corrected or deleted, and complain to your data protection authority."],
        open: ["Which laws apply (for example GDPR, UK GDPR, CCPA, UAE PDPL) and the answer time we promise."],
      },
    ],
  },
  retention: {
    title: "Keeping and deleting your design",
    sections: [
      {
        heading: "Today",
        text: ["Designs, photos and files are kept until someone on our team removes them. There is no automatic deletion and no delete button yet."],
        open: [
          "How long to keep an unpaid design.",
          "How long a buyer can download paid files.",
          "How long to keep casting reports, their photos, email addresses and logs.",
          "What must be kept for accounting after a deletion request.",
        ],
      },
      {
        heading: "Asking for deletion",
        text: ["Write to us with your design's link or order number."],
        open: ["The address to write to, how we check the request is yours, and the time to delete, backups and suppliers included.", "Whether the site should have its own delete button."],
      },
    ],
  },
};
