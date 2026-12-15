// Finds the item a passenger means from what they typed. No DOM, so tests/search.test.mjs runs it in Node.
// An exact label always wins. With `partial`, the first label that contains the text counts too.
export const findItem = (items, text, partial = false) => {
  const query = text.trim().toLowerCase();
  if (!query) return null;
  return (
    items.find(item => item.label.toLowerCase() === query) ??
    (partial ? items.find(item => item.label.toLowerCase().includes(query)) : null) ??
    null
  );
};
