const positions: Record<string, number[]> = {
  supplier: [51, 62, 300, 48],
  invoice_id: [566, 108, 196, 34],
  date: [529, 223, 228, 36],
  currency: [530, 269, 225, 31],
  subtotal: [405, 608, 355, 43],
  discount: [405, 660, 355, 40],
  tax: [405, 710, 355, 42],
  total: [400, 766, 361, 69],
};
export function Paper({
  number,
  active,
  hidden,
  problem,
}: {
  number: string;
  active: string;
  hidden: boolean;
  problem: boolean;
}) {
  const [x, y, w, h] = positions[active] || positions.total;
  return (
    <svg
      viewBox="0 0 812 955"
      role="img"
      aria-label="Fictional Kavira Traders purchase invoice"
      className="paper"
      xmlns="http://www.w3.org/2000/svg"
      fontFamily="Inter Variable, sans-serif"
      fontSize="20"
      fill="#253448"
    >
      <rect width="812" height="955" fill="#fffefa" />
      <g transform="translate(54 56)" fill="#13685c">
        <path d="M0 10 22 0v56L0 46z" />
        <path d="M27 23 47 3h22L43 29l24 24H44L27 36z" />
      </g>
      <text x="139" y="88" fontWeight="800" fontSize="28" fill="#14564e">
        Kavira Traders
      </text>
      <text x="140" y="115" fontSize="15" fill="#52616b" letterSpacing="1.3">
        WHOLESALE SUPPLIES
      </text>
      <g textAnchor="end">
        <text x="757" y="91" fontSize="36" letterSpacing="2" fontWeight="750">
          INVOICE
        </text>
        <text x="757" y="129" fontWeight="550" fill="#566172">
          No. {hidden ? "██████" : number}
        </text>
      </g>
      <path d="M54 165H758" stroke="#1a675a" strokeWidth="3" />
      <g fontSize="16" fill="#687582" letterSpacing="1.2" fontWeight="650">
        <text x="55" y="209">
          BILL TO
        </text>
        <text x="514" y="209">
          INVOICE DETAILS
        </text>
      </g>
      <text x="55" y="249" fontSize="23" fontWeight="700">
        Mihira Stores
      </text>
      <text x="55" y="291">
        Pune, Maharashtra
      </text>
      <text x="515" y="249">
        Date
      </text>
      <text x="515" y="291">
        Currency
      </text>
      <g textAnchor="end" fontWeight="550">
        <text x="756" y="249">
          18/12/2026
        </text>
        <text x="756" y="291">
          INR
        </text>
      </g>
      <rect x="54" y="341" width="704" height="55" rx="3" fill="#165d54" />
      <g fill="white" fontSize="18" fontWeight="600">
        <text x="72" y="376">
          Item description
        </text>
        <g textAnchor="end">
          <text x="402" y="376">
            Qty
          </text>
          <text x="547" y="376">
            Rate (₹)
          </text>
          <text x="741" y="376">
            Amount (₹)
          </text>
        </g>
      </g>
      {[
        ["A4 copier paper", "20", "320.00", "6,400.00"],
        ["Packing tape", "50", "96.00", "4,800.00"],
        ["Box files", "25", "120.00", "3,000.00"],
      ].map(([label, q, r, v], i) => (
        <g key={label} transform={"translate(0 " + (435 + i * 61) + ")"}>
          <text x="72">{label}</text>
          <g textAnchor="end">
            <text x="402">{q}</text>
            <text x="547">{r}</text>
            <text x="741">{v}</text>
          </g>
          <path d="M54 21H758" stroke="#cfd6d6" />
        </g>
      ))}
      {[
        ["Subtotal", "14,200.00"],
        ["Discount", "200.00"],
        ["Tax (18%)", "2,520.00"],
      ].map(([l, v], i) => (
        <g key={l} transform={"translate(0 " + (638 + i * 49) + ")"}>
          <text x="422">{l}</text>
          <text x="741" textAnchor="end">
            {v}
          </text>
        </g>
      ))}
      <path d="M405 760H758" stroke="#8a9794" strokeWidth="2" />
      <rect x="406" y="773" width="348" height="55" fill="#eaf3ed" />
      <g fontSize="23" fontWeight="750" fill="#114b46">
        <text x="422" y="809">
          Grand total
        </text>
        <text x="741" y="809" textAnchor="end">
          ₹16,520.00
        </text>
      </g>
      <text x="422" y="875" fill="#606871" fontSize="19">
        Cash tendered
      </text>
      <text x="741" y="875" textAnchor="end" fontSize="19">
        ₹17,000.00
      </text>
      <text x="55" y="921" fontSize="14" letterSpacing="2" fill="#687582">
        FICTIONAL SAMPLE / 01
      </text>
      <rect
        x={x}
        y={y}
        width={w}
        height={h}
        rx="5"
        stroke={problem ? "#d9890c" : "#078674"}
        strokeWidth="3"
        fill={problem ? "#ffa909" : "#009889"}
        fillOpacity=".12"
      />
    </svg>
  );
}
