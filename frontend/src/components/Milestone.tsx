/** An Indian kilometre stone. The cap colour is the real convention: yellow for national, green for state highways. */
export function Milestone({ name, size = "md" }: { name: string; size?: "sm" | "md" }) {
  const number = name.match(/\b(NH|SH)-?(\d+[A-Z]?)/);
  const expressway = /expressway/i.test(name);
  const cap = expressway ? "#1f6feb" : number?.[1] === "NH" ? "#f7c62f" : number ? "#3a9a58" : "#8b98ad";
  const text = number ? [number[1], number[2]] : expressway ? ["", "Exp"] : ["", "Rd"];
  const small = size === "sm";
  return (
    <span title={name} className={`inline-flex shrink-0 flex-col items-center overflow-hidden rounded-t-full rounded-b-[3px] bg-[#f4f1e8] text-center leading-none font-bold text-[#1a2438] ${small ? "h-8 w-7 text-[10px]" : "h-11 w-10 text-[13px]"}`}>
      <span className={`w-full ${small ? "h-3 pt-0.5" : "h-4.5 pt-1.5"} text-[9px]`} style={{ background: cap, color: cap === "#f7c62f" ? "#1a2438" : "#fff" }}>{text[0]}</span>
      <span className="flex flex-1 items-center pt-0.5">{text[1]}</span>
    </span>
  );
}
