// Unit tests for the {= expr } formulas in quoted text. Run with: deno test tool/formula_test.ts
import { evalFormulaText } from "./movas.ts";

const val = (expr: string, want: string) => {
  const r = evalFormulaText(`{= ${expr} }`);
  if (r.err !== undefined || r.text !== want) throw new Error(`${expr}: want "${want}", got "${r.text}"${r.err ? ` (err: ${r.err})` : ""}`);
};
const fails = (expr: string, want: string) => {
  const r = evalFormulaText(`{= ${expr} }`);
  if (r.err === undefined) throw new Error(`${expr}: want an error containing "${want}", got text "${r.text}"`);
  if (!r.err.includes(want)) throw new Error(`${expr}: error "${r.err}" lacks "${want}"`);
};

Deno.test("precedence and power", () => {
  val("2+3*4", "14");
  val("-2^2", "-4");
  val("2^3^2", "512");
  val("2^-1", "0.5");
  val("(2+3)*4", "20");
  val("1e3", "1000");
  val("0.4*10", "4");
});

Deno.test("round and the worked example", () => {
  val("round(100*(1-8^-0.4))", "56");
  val("round(2.345,2)", "2.35");
  val("round(-0.5)", "-1");
  val("round(0.5)", "1");
  val("round(2.5, 1)", "2.5");
});

Deno.test("min and max", () => {
  val("min(3, 1, 2)", "1");
  val("max(3, 1, 2)", "3");
  val("max(-1)", "-1");
});

Deno.test("other functions", () => {
  val("floor(-1.5)", "-2");
  val("ceil(1.2)", "2");
  val("abs(-3)", "3");
  val("sqrt(16)", "4");
});

Deno.test("text around formulas", () => {
  const r = evalFormulaText("Ideal efficiency: {= round(100*(1-8^-0.4)) }%");
  if (r.text !== "Ideal efficiency: 56%" || r.err) throw new Error(r.text);
  const two = evalFormulaText("{= 1+1 } and {= 2*2 }");
  if (two.text !== "2 and 4") throw new Error(two.text);
  if (evalFormulaText("no formula here").text !== "no formula here") throw new Error("plain text changed");
});

Deno.test("errors", () => {
  fails("1/0", "not finite");
  fails("foo(1)", 'unknown function "foo"');
  fails("pi", 'unknown name "pi"');
  fails("1+", "ends too soon");
  fails("(1", 'expected ")"');
  fails("round(1, 2, 3)", "calls round with 3 arguments");
  fails("1 2", 'unexpected "2"');
  fails("round(1, 2.5)", "whole number");
  const open = evalFormulaText("a {= 1+1 b");
  if (!open.err?.includes("no closing }")) throw new Error(`unclosed: ${open.err}`);
});
