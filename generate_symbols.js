// generate_symbols.js
const fs = require("fs");
const path = require("path");
const csv = require("csv-parser");

async function generate() {
  const symbols = [];
  const csvPath = path.join(__dirname, "EQUITY_L.csv");

  if (!fs.existsSync(csvPath)) {
    console.error("Error: EQUITY_L.csv not found in backend folder");
    process.exit(1);
  }

  fs.createReadStream(csvPath)
    .pipe(csv())
    .on("data", (row) => {
      if (row.SYMBOL) {
        const sym = row.SYMBOL.trim();
        symbols.push(sym);
      }
    })
    .on("end", () => {
      const jsonPath = path.join(__dirname, "nse_symbols.json");
      fs.writeFileSync(jsonPath, JSON.stringify(symbols, null, 2), "utf-8");
      console.log("✅ nse_symbols.json generated with", symbols.length, "symbols");
    });
}

generate();
