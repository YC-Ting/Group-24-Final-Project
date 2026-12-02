import interfaceMessages from '../../data/interface_messages.tsv?raw';
import courseMessages from '../../data/course_messages.tsv?raw';
import placeMessages from '../../data/place_messages.tsv?raw';

// Bundle translations so the interface can render while the API is waking up.
function readCatalogue(source) {
  const [header, ...rows] = source.trimEnd().split(/\r?\n/).map(line => line.split('\t'));
  return Object.fromEntries(header.slice(1).map((language, index) => [language,
    Object.fromEntries(rows.filter(row => row[index + 1]?.trim()).map(row => [row[0], row[index + 1]]))]));
}

const ui = readCatalogue(interfaceMessages);
const courses = readCatalogue(courseMessages);
const places = readCatalogue(placeMessages);
export const catalogue = Object.fromEntries(['en', 'my', 'id'].map(language =>
  [language, {...ui[language], ...places[language], ...courses[language]}]));

export function createTranslator(language) {
  const messages = catalogue[language] || {};
  const t = source => {
    if (messages[source]) return messages[source];
    // Automatic presence is stored in Chinese, but viewed in each friend's language.
    const course = /^正在上(.+)課$/.exec(source);
    if (course && messages['正在上{0}課']) {
      return messages['正在上{0}課'].replace('{0}', messages[course[1]] || course[1]);
    }
    return source;
  };
  return Object.assign(t, {language, messages});
}
