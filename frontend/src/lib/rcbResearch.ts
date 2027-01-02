export const playerNames: Record<string, string> = { "CH Gayle": "Chris Gayle", "V Kohli": "Virat Kohli", "AB de Villiers": "AB de Villiers" };
export const playerClasses: Record<string, string> = { "CH Gayle": "gayle", "V Kohli": "kohli", "AB de Villiers": "abd" };
export const categories = [
  ["Volume","Volume & team contribution"],
  ["Efficiency","Batting efficiency"],
  ["Consistency","Consistency & reliability"],
  ["Wins","Match-winning contribution"],
  ["Dependency","Dependency & irreplaceability"],
  ["Pressure","Pressure & rescue ability"],
  ["Tactical","Tactical & phase impact"],
] as const;
