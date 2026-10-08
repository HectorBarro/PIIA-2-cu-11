from mcp.server.fastmcp import FastMCP

mcp = FastMCP("ventas")

@mcp.tool()
def run_query(sql: str) -> list[dict]:
    """Ejecuta una consulta de solo lectura sobre la base de ventas."""
    return db.execute_readonly(sql)