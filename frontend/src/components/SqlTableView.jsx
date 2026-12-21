export default function SqlTableView({ title = "", columns = [], rows = [] }) {
  if (!columns || columns.length === 0) {
    return <div className="output-placeholder">(Empty table)</div>;
  }

  return (
    <div className="sql-table-wrap">
      {title && <div className="sql-table-title">{title}</div>}
      <div style={{ overflowX: "auto" }}>
        <table className="sql-grid-table">
          <thead>
            <tr>
              {columns.map((col, idx) => (
                <th key={idx}>{typeof col === "object" ? col.name : col}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.length === 0 ? (
              <tr>
                <td colSpan={columns.length} className="sql-null-cell">
                  (0 rows)
                </td>
              </tr>
            ) : (
              rows.map((row, rIdx) => (
                <tr key={rIdx}>
                  {columns.map((_, cIdx) => {
                    const val = row?.[cIdx];
                    return (
                      <td key={cIdx} className={val === null || val === undefined ? "sql-null-cell" : ""}>
                        {val === null || val === undefined ? "NULL" : String(val)}
                      </td>
                    );
                  })}
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
