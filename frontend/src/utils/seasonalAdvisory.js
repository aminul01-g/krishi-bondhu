/**
 * Seasonal advisory from the Bangladeshi rice calendar (static guidance by month).
 *
 * This is a *guide*, not live data: it derives from the normal crop calendar and
 * must be labeled as such wherever shown. Live weather numbers come from the
 * dashboard weather service (with its own provenance), never from this util.
 */
export function getSeasonalAdvisory(date = new Date()) {
  const month = date.getMonth() + 1; // 1..12

  if (month >= 11 || month === 1) {
    return {
      month,
      seasonBn: 'রবি মৌসুম',
      seasonEn: 'Rabi season',
      titleBn: 'ধান চাষের পরামর্শ',
      titleEn: 'Rice advisory',
      tipBn: 'বোরো ধানের চারা রোপণের সময়। জমি ভালোভাবে তৈরি করে সারি রোপণ করুন, সেচের পানি ধরে রাখুন এবং ইউরিয়া ভাগে ভাগে প্রয়োগ করুন।',
      tipEn: 'Boro rice transplanting window. Prepare the land well, transplant in rows, keep irrigation water managed, and split urea applications.',
    };
  }
  if (month >= 2 && month <= 4) {
    return {
      month,
      seasonBn: 'রবি মৌসুম',
      seasonEn: 'Rabi season',
      titleBn: 'ধান চাষের পরামর্শ',
      titleEn: 'Rice advisory',
      tipBn: 'বোরো ধানের কুশি ও শীষ বের হওয়ার সময়। এই সময় সেচ সবচেয়ে গুরুত্বপূর্ণ — জমি শুকিয়ে যেতে দেবেন না, পোকার আক্রমণ নিয়মিত পরীক্ষা করুন।',
      tipEn: 'Boro rice tillering and panicle stage. Irrigation is most critical now — do not let the field dry out, and scout regularly for pests.',
    };
  }
  if (month >= 5 && month <= 6) {
    return {
      month,
      seasonBn: 'খরিফ মৌসুম',
      seasonEn: 'Kharif season',
      titleBn: 'ধান চাষের পরামর্শ',
      titleEn: 'Rice advisory',
      tipBn: 'আমন ধানের চারা তৈরির সময়। স্বাস্থ্যবান চারা বাছাই করুন, বীজতলা সার প্রয়োগ করে শক্ত করুন এবং সময়মতো রোপণের প্রস্তুতি নিন।',
      tipEn: 'Aman rice nursery period. Raise healthy seedlings, strengthen the nursery bed with fertilizer, and prepare for timely transplanting.',
    };
  }
  if (month >= 7 && month <= 9) {
    return {
      month,
      seasonBn: 'খরিফ মৌসুম',
      seasonEn: 'Kharif season',
      titleBn: 'ধান চাষের পরামর্শ',
      titleEn: 'Rice advisory',
      tipBn: 'আমন ধান রোপণ ও কুশি ছাড়ার সময়। অতিরিক্ত নাইট্রোজেন এড়িয়ে চলুন, পোকার উপর নজর রাখুন এবং প্রয়োজন অনুযায়ী সেচ/নিষ্কাশন সামঞ্জস্য করুন।',
      tipEn: 'Aman transplanting and tillering. Avoid excess nitrogen, watch for pests, and adjust irrigation/drainage to field conditions.',
    };
  }
  return {
    month,
    seasonBn: 'খরিফ মৌসুম',
    seasonEn: 'Kharif season',
    titleBn: 'ধান চাষের পরামর্শ',
    titleEn: 'Rice advisory',
    tipBn: 'আমন ধান পাকার ও কাটার সময়। শীষের ৮০–৮৫% সোনালি হলে কাটুন, ধান ভালোভাবে শুকিয়ে সংরক্ষণ করুন যাতে ক্ষতি কমে।',
    tipEn: 'Aman harvest window. Cut when 80–85% of grains turn golden, and dry the paddy well before storage to reduce losses.',
  };
}

export const SEASONAL_SOURCE_NOTE_BN = 'মৌসুমী ক্যালেন্ডার অনুযায়ী সাধারণ নির্দেশনা — আবহাওয়ার হালনাগাদ তথ্যের জন্য উপরের কার্ড দেখুন।';
