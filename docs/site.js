const phases = {
  day: {
    image: "assets/denni-laser.webp",
    alt: "Žlutý LightBot střílí laserem na torpéda vedle řady hvězdic.",
    caption: "Laserové dělo",
  },
  night: {
    image: "assets/nocni-roj.webp",
    alt: "Noční LightBot vysílá bílou rázovou vlnu mezi křížícími se řadami hvězdic.",
    caption: "Rázová vlna",
  },
};

const hero = document.querySelector("#hero-game");
const heroShot = document.querySelector("#hero-shot");
const phaseCaption = document.querySelector("#phase-caption");
const phaseSwitch = hero.querySelector(".phase-switch");
const phaseButtons = [...phaseSwitch.querySelectorAll("button")];

for (const button of phaseButtons) {
  button.addEventListener("click", () => {
    const phase = button.dataset.phase;
    hero.dataset.phase = phase;
    heroShot.src = phases[phase].image;
    heroShot.alt = phases[phase].alt;
    phaseCaption.textContent = phases[phase].caption;
    for (const option of phaseButtons) {
      option.setAttribute("aria-pressed", String(option === button));
    }
  });
}
phaseSwitch.hidden = false;

const viewer = document.querySelector("#gallery-viewer");
if (typeof viewer.showModal === "function") {
  const viewerImage = viewer.querySelector("img");
  const viewerTitle = viewer.querySelector("#viewer-title");

  for (const link of document.querySelectorAll("[data-gallery]")) {
    link.addEventListener("click", (event) => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      viewerImage.src = link.href;
      viewerImage.alt = link.querySelector("img").alt;
      viewerTitle.textContent = link.closest("figure").querySelector("figcaption strong").textContent;
      viewer.showModal();
    });
  }
  viewer.addEventListener("click", (event) => {
    if (event.target === viewer) viewer.close();
  });
}

const repository = "tvio/lightbot";
const releasePage = `https://github.com/${repository}/releases`;
const assetPatterns = {
  windows: /^LightBot-.+-windows-x64\.zip$/i,
  linux: /^lightbot_.+_amd64\.deb$/i,
  macos: /^LightBot-.+-macos-arm64\.dmg$/i,
};
const releaseStatus = document.querySelector("#release-status");

function verifiedDownload(asset) {
  if (typeof asset?.browser_download_url !== "string") return null;
  const url = new URL(asset.browser_download_url, releasePage);
  const inRepository = url.pathname.startsWith(`/${repository}/releases/download/`);
  return url.origin === "https://github.com" && inRepository ? url.href : null;
}

async function loadDownloads() {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 4500);

  try {
    const response = await fetch(`https://api.github.com/repos/${repository}/releases/latest`, {
      signal: controller.signal,
    });
    if (response.status === 404) {
      releaseStatus.textContent = "Veřejné balíčky se tu objeví po vydání na GitHubu.";
      return;
    }
    if (!response.ok) return;

    const release = await response.json();
    let available = 0;
    for (const card of document.querySelectorAll("[data-platform]")) {
      const filePattern = assetPatterns[card.dataset.platform];
      const asset = release.assets.find((entry) => filePattern.test(entry.name));
      const url = verifiedDownload(asset);
      if (!url) continue;

      const link = card.querySelector(".download-link");
      link.href = url;
      link.textContent = "Stáhnout";
      link.setAttribute("aria-label", `Stáhnout LightBot pro ${card.querySelector("h3").textContent}`);
      available += 1;
    }

    releaseStatus.textContent = available
      ? `Nejnovější vydání ${release.tag_name} · ${available} ze 3 balíčků ke stažení`
      : "V nejnovějším vydání zatím nejsou instalační balíčky.";
  } catch {
    // Odkazy na GitHub Releases fungují i při výpadku API nebo při místním náhledu.
  } finally {
    clearTimeout(timeout);
  }
}

loadDownloads();
