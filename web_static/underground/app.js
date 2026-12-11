/* ============================================================
   BELARUS UNDERGROUND · /Underground_guide
   Bilingual (EN default / RU), Tinder-style quiz, venue modals.
   Hand-built, no frameworks, no build step.
   ============================================================ */
(() => {
  'use strict';

  const KEYS = ['BW', 'AP', 'R', 'TNT', 'FN', 'SL', 'CO', 'VTB'];
  const ORDER = ['BW', 'AP', 'R', 'TNT', 'FN', 'SL', 'CO', 'VTB'];
  const TOTAL = 14;
  const SWIPE_THRESHOLD = 88;

  /* ---------------- interface copy ---------------- */

  const I18N = {
    en: {
      pageTitle: 'BELARUS UNDERGROUND — Where should you gig?',
      metaDescription: 'A secret guide to the Belarusian underground scene and a joke test: which bar is yours? Swipe right for yes, left for no.',
      mainSite: 'Main site',
      brandAria: 'GigsArchive — home',
      langLabel: 'Language',
      heroKicker: 'Secret guide · 8 venues · 4 cities',
      heroSubtitle: 'Where the music lives',
      heroSublineStamp: 'Minsk · Grodno · Brest · Vitebsk',
      intro1: 'Do you enjoy more than just travelling along well-known tourist routes? Do you want to get to know a country from the inside, looking beyond the facades of wide boulevards, museums and conventional entertainment?',
      intro2: 'We invite you to explore the Belarusian underground music scene! Discover where you can headbang at a metal gig and where you can sit back and enjoy some smooth jazz.',
      intro3: 'Feel Belarus through its music!',
      heroTestPrompt: 'And to make it easier to decide where to spend the evening, we’ve prepared a short test: “Which bar suits you?” Find your bar soulmate!',
      ctaVenues: 'See the venues',
      ctaTest: 'Skip to the test',
      passBig: 'Admit<br>one',
      passVenues: 'venues',
      passCities: 'cities',
      passQuestions: 'questions',
      passFoot: 'Not for tourists. For insiders.',
      venuesEyebrow: 'Venue map',
      venuesTitle: 'Eight spots<br><span class="title-scrap">on the map</span>',
      venuesDesc: 'The bars and live venues that made it into the test. From a legendary Minsk club to a pirate tavern with no address. Logos exactly as they are.',
      venueNote: 'Eight venues, eight characters. Some are tiny and loud, some are big and legendary, and one has no address at all.',
      openDetails: 'Open description',
      openVenueAria: 'Open description: {name}',
      testEyebrow: 'A joke psychological test',
      testTitle: 'Where should you<br><em>gig?</em>',
      testDesc: "The test doesn't pretend to be scientific. It just wants you not to stand indecisively in front of a gig poster on Friday.",
      inviteLead: "Fourteen questions, two answers, eight venues — from a legendary Minsk bar to a pirate tavern with no address. Don't answer “correctly”, answer honestly: there are no correct answers here anyway, only your bar.",
      quote: '“There are no right answers. Only Friday.”',
      legendLeft: 'Left',
      legendLeftSmall: 'no',
      legendRight: 'Right',
      legendRightSmall: 'yes',
      inviteNote: "You don't have to count anything: the score is calculated for you. Drag the card with your finger or mouse, press the buttons — or use the arrow keys.",
      startTest: 'Start the test',
      factQuestions: 'questions',
      factAnswers: 'answers',
      factVenues: 'venues',
      inThisTest: 'In this test',
      factsNote: 'The last three questions are a blitz. If the leaders are tied, they decide the outcome.',
      quizModeMain: 'Main part',
      quizModeBlitz: 'Blitz · tie-breaker',
      cardQuestion: 'Question',
      cardBlitz: 'Blitz',
      cardHintHonest: 'Honestly?',
      cardHintBlitz: 'Tie-breaker',
      swipeLeft: '← no',
      swipeDrag: 'drag the card',
      swipeRight: 'yes →',
      quizTip: 'Be honest. There are no right answers here anyway.',
      calcKicker: 'One second',
      calcText: 'Counting the score',
      resultLabel: 'Result',
      resultTestName: 'the “Where should you gig?” test',
      resultPageTitle: 'your bar · BELARUS UNDERGROUND',
      match: 'Match',
      yourBar: 'Your bar',
      address: 'Address',
      entry: 'Entry',
      hours: 'Hours',
      takeWithYou: 'Take with you',
      atmosphere: 'Atmosphere',
      photosSuffix: 'from the archive · click to enlarge',
      logoOnly: 'Logo from the archive · no photos yet',
      noPhotosTitle: 'No photos yet — just the logo',
      noPhotosText: 'The archive has no photos of this venue yet. But there is a stage, loud punk and five-ruble entry. Come and take the shot yourself.',
      alsoTitle: 'If this bar is closed',
      alsoDesc: 'Your next best options',
      share: 'Share the result',
      restart: 'Take it again',
      backTop: 'Back to top',
      footer: 'The test is based on the BELARUS UNDERGROUND · WHERE THE MUSIC LIVES guide. Prices, opening hours and gig calendars change — check the original source.',
      footerJoke: 'Scientific value: zero. Practical value: one Friday.',
      shareText: 'I took the “Where should you gig?” test — my bar is {name}. Match {match}%.',
      copied: 'Link and result copied',
      copyFailed: "Couldn't copy — just show the screen",
      close: 'Close',
      modalAbout: 'About the venue',
      authorLabel: 'Author of the material',
      authorName: 'Sialitskaya Viktoryia.',
      authorMeta: 'Sialitskaya Viktoryia. Chief Marketing Officer of Gigs Archive',
      creditsLabel: 'Credits',
      materialSourceFooter: 'Photos and videos come from the venues’ official Instagram accounts.',
      materialSourceModal: 'Photo and video source: the venue’s official Instagram account.',
      venuePhotos: 'Photos',
      modalGalleryHint: 'Click a photo to enlarge',
      noVenuePhotos: 'No photos in the archive yet — only the logo.',
      venueVideo: 'Video',
      videoNumber: 'Video {n}',
      logoAlt: '{name} logo',
      photoAlt: '{name} — photo {n}',
      openPhoto: 'Open photo: {name}, {n} of {total}',
      answerNo: 'Answer no',
      answerYes: 'Answer yes',
      lightboxLabel: 'Photo viewer',
      prevPhoto: 'Previous photo',
      nextPhoto: 'Next photo',
      noscript: 'This page needs JavaScript for the swipe test. Turn it on and come back for your bar.'
    },
    ru: {
      pageTitle: 'BELARUS UNDERGROUND — Где тебе гигать?',
      metaDescription: 'Секретный гид по белорусской андеграунд-сцене и шуточный тест: какой бар — твой. Свайп вправо — да, влево — нет.',
      mainSite: 'На главную',
      brandAria: 'GigsArchive — на главную',
      langLabel: 'Язык',
      heroKicker: 'Секретный гид · 8 мест · 4 города',
      heroSubtitle: 'Где живёт музыка',
      heroSublineStamp: 'Минск · Гродно · Брест · Витебск',
      intro1: 'Вы любите не просто путешествовать по известным туристическим маршрутам, а действительно узнавать страны изнутри? Заглядывать за фасад широких проспектов, музеев и привычного досуга?',
      intro2: 'Предлагаем вам карту белорусской андеграунд-сцены! Здесь вы узнаете, где можно потрясти волосами на металл-концерте, а где — уютно посидеть под джазовые аккорды.',
      intro3: 'Почувствуйте Беларусь через её музыку!',
      heroTestPrompt: 'А чтобы тебе было проще решить, где провести вечер, мы подготовили небольшой тест «Какой бар тебе подходит?» Найди свою барную половинку!',
      ctaVenues: 'Смотреть места',
      ctaTest: 'Сразу к тесту',
      passBig: 'Пропуск<br>один',
      passVenues: 'площадок',
      passCities: 'города',
      passQuestions: 'вопросов',
      passFoot: 'Не для туристов. Для своих.',
      venuesEyebrow: 'Карта мест',
      venuesTitle: 'Восемь точек<br><span class="title-scrap">на карте</span>',
      venuesDesc: 'Бары и концертные залы, которые попали в тест. От легендарного минского клуба до пиратской таверны без адреса. Логотипы — как есть.',
      venueNote: 'Восемь мест — восемь характеров. Где-то тесно и громко, где-то просторно и легендарно, а где-то вообще нет адреса.',
      openDetails: 'Открыть описание',
      openVenueAria: 'Открыть описание: {name}',
      testEyebrow: 'Шуточный психологический тест',
      testTitle: 'Где тебе<br><em>гигать?</em>',
      testDesc: 'Тест не претендует на научность. Он претендует на то, чтобы в пятницу ты не стоял в нерешительности перед афишей.',
      inviteLead: 'Четырнадцать вопросов, два варианта ответа, восемь мест — от легендарного минского бара до пиратской таверны без адреса. Отвечай не «правильно», а честно: правильных ответов тут всё равно нет, есть только твой бар.',
      quote: '«Правильных ответов нет. Есть только пятница»',
      legendLeft: 'Влево',
      legendLeftSmall: 'нет',
      legendRight: 'Вправо',
      legendRightSmall: 'да',
      inviteNote: 'Ничего считать не нужно: баллы посчитаются сами. Тяни карточку пальцем или мышкой, жми кнопки — или используй стрелки на клавиатуре.',
      startTest: 'Начать тест',
      factQuestions: 'вопросов',
      factAnswers: 'варианта',
      factVenues: 'баров',
      inThisTest: 'В этом тесте',
      factsNote: 'Последние три вопроса — блиц. Если лидеры набрали поровну, решают именно они.',
      quizModeMain: 'Основная часть',
      quizModeBlitz: 'Блиц · решает ничьи',
      cardQuestion: 'Вопрос',
      cardBlitz: 'Блиц',
      cardHintHonest: 'Честно?',
      cardHintBlitz: 'Решает ничьи',
      swipeLeft: '← нет',
      swipeDrag: 'тяни карточку',
      swipeRight: 'да →',
      quizTip: 'Честно. Тут всё равно нет правильных ответов.',
      calcKicker: 'Секунду',
      calcText: 'Считаем баллы',
      resultLabel: 'Результат',
      resultTestName: 'тест «Где тебе гигать?»',
      resultPageTitle: 'твой бар · BELARUS UNDERGROUND',
      match: 'Совпадение',
      yourBar: 'Твой бар',
      address: 'Адрес',
      entry: 'Вход',
      hours: 'Часы',
      takeWithYou: 'Взять с собой',
      atmosphere: 'Атмосфера',
      photosSuffix: 'из архива · нажми, чтобы увеличить',
      logoOnly: 'Логотип из архива · фото пока нет',
      noPhotosTitle: 'Фото пока нет — только логотип',
      noPhotosText: 'В архиве этого места пока нет фотографий. Зато есть сцена, громкий панк и вход за пятёрку. Приходи и сделай кадр сам.',
      alsoTitle: 'Если этот бар закрыт',
      alsoDesc: 'Твои ближайшие варианты',
      share: 'Поделиться результатом',
      restart: 'Пройти ещё раз',
      backTop: 'Наверх',
      footer: 'Тест составлен по гиду BELARUS UNDERGROUND · ГДЕ ЖИВЁТ МУЗЫКА. Цены, часы работы и афиши меняются — сверяйся с первоисточником.',
      footerJoke: 'Научной ценности ноль, практической — одна пятница.',
      shareText: 'Я прошёл тест «Где тебе гигать?» — мой бар: {name}. Совпадение {match}%.',
      copied: 'Ссылка и результат скопированы',
      copyFailed: 'Не получилось скопировать — просто покажи экран',
      close: 'Закрыть',
      modalAbout: 'О месте',
      authorLabel: 'Автор материала',
      authorName: 'Селицкая Виктория.',
      authorMeta: 'Селицкая Виктория. Chief Marketing Officer of Gigs Archive',
      creditsLabel: 'Автор материала',
      materialSourceFooter: 'Фото и видео — с официальных аккаунтов Instagram заведений.',
      materialSourceModal: 'Источник фото и видео: официальный аккаунт Instagram заведения.',
      venuePhotos: 'Фотографии',
      modalGalleryHint: 'Нажми на фото, чтобы увеличить',
      noVenuePhotos: 'Фотографий в архиве пока нет — только логотип.',
      venueVideo: 'Видео',
      videoNumber: 'Видео {n}',
      logoAlt: 'Логотип {name}',
      photoAlt: '{name} — фото {n}',
      openPhoto: 'Открыть фото: {name}, {n} из {total}',
      answerNo: 'Ответить нет',
      answerYes: 'Ответить да',
      lightboxLabel: 'Просмотр фотографии',
      prevPhoto: 'Предыдущая фотография',
      nextPhoto: 'Следующая фотография',
      noscript: 'Для свайпов нужен JavaScript. Включи его — и возвращайся за своим баром.'
    }
  };

  /* ---------------- questions (weights match GIG_QUIZ_bars.docx) ---------------- */

  const QUESTIONS = [
    {
      en: 'Would you head to Grodno or Brest for the weekend if they promised the right sound?',
      ru: 'Ты готов рвануть в Гродно или Брест на выходные, если там обещают правильный звук?',
      yes: { FN: 5, CO: 4 },
      no: { BW: 1, AP: 1, R: 1, TNT: 1, SL: 1, VTB: 1 }
    },
    {
      en: 'Do you prefer an intimate room for a hundred people to a big stage and a crowd?',
      ru: 'Тебе важнее камерный зал на сотню человек, чем большая сцена с толпой?',
      yes: { BW: 5, FN: 3, SL: 1, VTB: 2 },
      no: { AP: 1, R: 4, TNT: 2, CO: 2 }
    },
    {
      en: 'Are you ready to sing along to proven hits all evening instead of discovering new names?',
      ru: 'Ты готов весь вечер подпевать проверенным хитам, а не открывать новые имена?',
      yes: { TNT: 5, SL: 2, CO: 2 },
      no: { BW: 3, FN: 1, VTB: 3 }
    },
    {
      en: 'Perfect evening: a DJ set, a lecture on the history of rock \'n\' roll and a vinyl market — all in one place?',
      ru: 'Идеальный вечер: диджей-сет, лекция об истории рок-н-ролла и виниловый маркет — всё в одном месте?',
      yes: { AP: 5, FN: 1 },
      no: { BW: 1, R: 1, TNT: 1, CO: 1 }
    },
    {
      en: 'Would you sing along to “What Shall We Do with the Drunken Sailor?” even if you only remember the chorus?',
      ru: 'Ты бы спел хором «What Shall We Do with the Drunken Sailor?», даже если помнишь только припев?',
      yes: { SL: 7 },
      no: { BW: 1, AP: 1, FN: 1, VTB: 1 }
    },
    {
      en: "Do you have a guitar, and would you join a jam even if the room doesn't know you?",
      ru: 'У тебя есть гитара, и ты не против выйти на джем, даже если зал тебя не знает?',
      yes: { AP: 1, FN: 5, VTB: 1 },
      no: { R: 1, TNT: 1, CO: 1 }
    },
    {
      en: 'Are a quiz and a football broadcast enough reason to leave the house?',
      ru: 'Квиз и трансляция футбола — достаточный повод выйти из дома?',
      yes: { TNT: 1, CO: 4 },
      no: { BW: 1, AP: 1, SL: 1, VTB: 1 }
    },
    {
      en: 'Five rubles for three punk bands at a cultural centre — is that your perfect evening?',
      ru: 'Пять рублей за три панк-группы в ДК — это твой идеальный вечер?',
      yes: { FN: 1, VTB: 5 },
      no: { AP: 1, R: 1, TNT: 1 }
    },
    {
      en: 'Are you ready to wait a month for one big concert, and then go all out?',
      ru: 'Ты готов месяц ждать один большой концерт, но потом оторваться по полной?',
      yes: { R: 4, CO: 1 },
      no: { BW: 1, AP: 1, SL: 1, VTB: 1 }
    },
    {
      en: 'Is a literary evening with live music more interesting to you than another rock concert?',
      ru: 'Литературный вечер с живой музыкой тебе интереснее очередного рок-концерта?',
      yes: { AP: 5, FN: 1 },
      no: { TNT: 1, CO: 1, VTB: 1 }
    },
    {
      en: 'Does it bother you that the place has no permanent address and meets in different taverns?',
      ru: 'Тебя не смущает, что у места нет постоянного адреса и встречаться надо в разных тавернах?',
      yes: { SL: 6 },
      no: { R: 1, TNT: 1, CO: 1 }
    },
    {
      en: 'Would you pay 45 BYN for entry if the venue is legendary?',
      ru: 'Ты готов отдать 45 BYN за вход, если место легендарное?',
      yes: { R: 4, CO: 1 },
      no: { FN: 1, SL: 1, VTB: 4 }
    },
    {
      en: 'Is music bingo on a Wednesday your kind of sport?',
      ru: 'Музыкальное бинго в среду — это твой вид спорта?',
      yes: { TNT: 5, CO: 1 },
      no: { AP: 1, R: 1, FN: 1 }
    },
    {
      en: 'Do you know what “AI slop” means, and does the very thought of it make you shudder?',
      ru: 'Ты знаешь, что такое «нейрослоп», и тебя передёргивает от одной мысли о нём?',
      yes: { BW: 7, VTB: 1 },
      no: { AP: 1, TNT: 1, CO: 1 }
    }
  ];

  /* ---------------- venues ---------------- */

  const VENUES = {
    BW: {
      folder: 'BW', num: '01',
      name: { en: 'BW.spot', ru: 'BW.spot' },
      city: { en: 'Minsk', ru: 'Минск' },
      type: { en: 'Rock bar', ru: 'Рок-бар' },
      tagline: { en: 'Small room, big posters', ru: 'Маленький зал, большие афиши' },
      about: {
        en: "A small but famous rock bar and one of the pillars holding up Belarus's independent underground music scene. Every Friday and Saturday, the place comes alive with gigs spanning all kinds of genres: rock, punk, indie, metal, black metal, alternative, pop, prog — and anything else you can think of. The gig posters deserve a special mention: always original artwork, absolutely no AI slop!",
        ru: 'Небольшой, но очень известный минский рок-бар. Один из столпов, на которых держится живая авторская андеграунд-сцена Беларуси. Здесь регулярно гремят разножанровые концерты: рок, панк, инди, метал, блэк-метал, альтернатива, поп, прог и всё, что вы ещё можете придумать. Отдельного внимания заслуживают афиши: всегда оригинальный дизайн, никакого нейрослопа!'
      },
      result: {
        en: 'You came for the music, not the interior. You need a tight room where black metal can roar on Friday and indie on Saturday, and where a human draws the poster, not a neural network. You respect those who build the scene with their own hands and won\'t pay for pretence: 15–20 BYN is a fair price. Your motto: “Better cramped than never.”',
        ru: 'Ты пришёл за музыкой, а не за интерьером. Тебе нужен тесный зал, где в пятницу может греметь блэк-метал, а в субботу — инди, и где афишу рисует человек, а не нейросеть. Ты уважаешь тех, кто делает сцену руками, и не готов платить за пафос: 15–20 BYN — честная цена. Твой девиз: «Лучше тесно, чем никак».'
      },
      address: { en: 'Minsk, 9 Kulman Street', ru: 'Минск, ул. Кульман, 9' },
      price: { en: 'usually 15–20 BYN', ru: 'обычно 15–20 BYN' },
      hours: { en: 'Mon–Thu 14:00–02:00; Fri 14:00–05:00; Sat 12:00–05:00; Sun 12:00–02:00', ru: 'пн–чт 14:00–02:00; пт 14:00–05:00; сб 12:00–05:00; вс 12:00–02:00' },
      take: { en: 'earplugs, cash and respect for the posters.', ru: 'беруши, наличные и уважение к афишам.' },
      links: [
        { label: { en: 'Instagram', ru: 'Instagram' }, url: 'https://www.instagram.com/bw.spot' },
        { label: { en: 'On the map', ru: 'На карте' }, url: 'https://maps.app.goo.gl/RByxfBAQTkpWY8Sd8' }
      ]
    },
    AP: {
      folder: 'AccidentalPoint', num: '02',
      name: { en: 'Accidental Point', ru: 'Accidental Point' },
      city: { en: 'Minsk', ru: 'Минск' },
      type: { en: 'Creative space', ru: 'Творческое пространство' },
      tagline: { en: 'A gig with a lecture attached', ru: 'Концерт с лекцией в придачу' },
      about: {
        en: 'A creative space with a great bar and kitchen, where underground music meets club culture. The programme includes DJ sets, jazz nights, parties, vinyl and cassette fairs. You can also catch hip-hop and rap events, literary evenings accompanied by live music, and talks exploring the history of rock \'n\' roll. A place for those who enjoy anything beyond the usual nightlife routine.',
        ru: 'Творческое пространство с хорошим баром и кухней, где андеграунд встречается с клубной культурой. Здесь проходят диджей-сеты, джазовые вечера, вечеринки, маркеты виниловых пластинок и кассет. В программе также можно найти хип-хоп и рэп, литературные вечера с музыкальным сопровождением и лектории об истории рок-н-ролла. Место для тех, кому интересно всё, что выходит за рамки привычного досуга.'
      },
      result: {
        en: "Just listening to a band isn't enough — you want context. First a vinyl market, then a lecture on the history of rock 'n' roll, then a DJ set, and definitely with proper food. You collect experiences (and possibly cassettes), and you understand the word 'underground' broadly: from hip-hop to a literary evening.",
        ru: 'Тебе мало просто послушать группу — подавай контекст. Сначала виниловый маркет, потом лекция об истории рок-н-ролла, потом диджей-сет, и обязательно с нормальной едой. Ты коллекционируешь впечатления (и, возможно, кассеты), а слово «андеграунд» понимаешь широко: от хип-хопа до литературного вечера.'
      },
      address: { en: 'Minsk, 21 Kalvaryiskaya Street', ru: 'Минск, ул. Кальварийская, 21' },
      price: { en: 'usually free, some events up to 40 BYN', ru: 'обычно свободный, иногда до 40 BYN' },
      hours: { en: 'Tue–Thu 17:00–23:00; Fri 17:00–03:00; Sat 12:00–03:00; Sun 12:00–23:00', ru: 'вт–чт 17:00–23:00; пт 17:00–03:00; сб 12:00–03:00; вс 12:00–23:00' },
      take: { en: 'curiosity and money for a record.', ru: 'любопытство и деньги на пластинку.' },
      links: [
        { label: { en: 'Instagram', ru: 'Instagram' }, url: 'https://www.instagram.com/accidentalpoint' },
        { label: { en: 'On the map', ru: 'На карте' }, url: 'https://maps.app.goo.gl/DyktwcMRL1SkxC1y6' }
      ]
    },
    R: {
      folder: 'Reactor', num: '03',
      name: { en: 'Reactor', ru: '«Реактор»' },
      city: { en: 'Minsk', ru: 'Минск' },
      type: { en: 'Club · big stage', ru: 'Клуб · большая сцена' },
      tagline: { en: 'Big stage, big legend', ru: 'Большая сцена, большая легенда' },
      about: {
        en: "A legendary Minsk club with a history dating back to the late 1990s. Back in the day, Reactor was one of the city's main rock venues, hosting both Belarusian and international acts, including some big names from the global metal scene. The club closed in 2011 but reopened at its original location on Vera Khoruzhey Street in July 2024. Today, Reactor is all about major gigs and loud raves. Events are less frequent than at smaller music bars, but they draw sizeable crowds. A big stage, powerful sound and an atmosphere made for letting loose — this is the place to go all out.",
        ru: 'Легендарный минский клуб с историей, уходящей в конец 1990-х. В своё время «Реактор» был одной из главных рок-площадок столицы: здесь выступали белорусские и зарубежные исполнители, включая известных представителей мировой метал-сцены. В 2011 году клуб закрылся, но в июле 2024-го вновь открыл двери по старому адресу на улице Веры Хоружей. Сегодня «Реактор» — место для масштабных концертов и шумных рейвов. События здесь проходят не так часто, как в небольших музыкальных барах, зато собирают внушительную публику. Большая сцена, громкий звук и атмосфера, располагающая к тому, чтобы как следует оторваться.'
      },
      result: {
        en: "You don't like to scatter yourself: better rarely, but bigger. You're drawn to legend, loud sound and a crowd you can get lost in. You're ready to wait a month, but then you'll go off so hard the neighbours will know. Just check the gig calendar: Reactor doesn't draw a crowd every day.",
        ru: 'Ты не любишь мельтешить: лучше реже, да крупнее. Тебя манит легендарность, громкий звук и толпа, в которой можно потеряться. Ты готов ждать месяц, зато потом оторвёшься так, что соседи узнают. Главное — проверить афишу: «Реактор» собирает толпу не каждый день.'
      },
      address: { en: 'Minsk, 29 Vera Khoruzhey Street', ru: 'Минск, ул. Веры Хоружей, 29' },
      price: { en: 'usually 25–45 BYN', ru: 'обычно 25–45 BYN' },
      hours: { en: 'mainly evenings; check the gig calendar', ru: 'преимущественно вечером; проверь афишу' },
      take: { en: 'earplugs, a charged phone and readiness for the crowd.', ru: 'беруши, заряженный телефон и готовность к толпе.' },
      links: [
        { label: { en: 'Instagram', ru: 'Instagram' }, url: 'https://www.instagram.com/reaktorminsk/' },
        { label: { en: 'On the map', ru: 'На карте' }, url: 'https://maps.app.goo.gl/97AfwERLTx8PL3vw9' }
      ]
    },
    TNT: {
      folder: 'TNT', num: '04',
      name: { en: 'TNT Rock Club', ru: 'TNT Rock Club' },
      city: { en: 'Minsk', ru: 'Минск' },
      type: { en: "Home of rock 'n' roll", ru: 'Дом рок-н-ролла' },
      tagline: { en: "Home of rock 'n' roll", ru: 'Дом рок-н-ролла' },
      about: {
        en: "A rock bar and club that proudly calls itself the Home of Rock 'n' Roll. With its rock-inspired interior and packed music programme, TNT hosts both original bands and cover and tribute acts performing hits by famous rock artists. Beyond live gigs, you can also catch music bingo (usually on Wednesdays and Thursdays) and themed parties. A great place to meet up with friends, sing along to your favourite rock classics and make some noise!",
        ru: 'Рок-бар и клуб, который по праву называет себя домом рок-н-ролла. Атмосферный интерьер, пропитанный рок-культурой, и насыщенная музыкальная программа: здесь выступают как авторские группы, так и кавер-бэнды и трибьют-проекты, исполняющие хиты известных рок-исполнителей. Помимо живых концертов, в клубе проводят музыкальное бинго (обычно по средам и четвергам) и тематические вечеринки. Отличное место, чтобы встретиться с друзьями, вспомнить любимые рок-хиты и как следует пошуметь.'
      },
      result: {
        en: "You know the words to every hit and don't consider a cover band a sin. It matters to you to come with friends, sing along, make noise and maybe win music bingo on Wednesday. For you, rock 'n' roll isn't a genre, it's a reason to get together. And yes, tributes are art too.",
        ru: 'Ты знаешь слова всех хитов и не считаешь кавер-бэнд грехом. Тебе важно прийти с компанией, подпевать, шуметь и по возможности выиграть музыкальное бинго в среду. Рок-н-ролл для тебя — не жанр, а повод собраться. И да, трибьюты — это тоже искусство.'
      },
      address: { en: 'Minsk, 9A Revolyutsionnaya Street', ru: 'Минск, ул. Революционная, 9А' },
      price: { en: 'free to 35 BYN', ru: 'от 0 до 35 BYN' },
      hours: { en: 'Mon–Tue closed; Wed 18:00–23:00; Thu, Sun 18:00–02:00; Fri–Sat 18:00–04:00', ru: 'пн–вт закрыто; ср 18:00–23:00; чт, вс 18:00–02:00; пт–сб 18:00–04:00' },
      take: { en: 'friends and knowledge of the chorus.', ru: 'компанию и знание припева.' },
      links: [
        { label: { en: 'Instagram', ru: 'Instagram' }, url: 'https://www.instagram.com/tntrockclub/' },
        { label: { en: 'On the map', ru: 'На карте' }, url: 'https://maps.app.goo.gl/182XzN1w12T2aXuX8' }
      ]
    },
    FN: {
      folder: 'Bar5Grodno', num: '05',
      name: { en: 'BAR FIVE-NO', ru: 'BAR FIVE-NO' },
      city: { en: 'Grodno', ru: 'Гродно' },
      type: { en: 'Live music · jams', ru: 'Живая музыка · джемы' },
      tagline: { en: 'The Grodno jam', ru: 'Гродненский джем' },
      about: {
        en: "A rock bar and live music venue in Grodno, hosting artists and bands from all over Belarus. The programme includes jam sessions, open guitar nights and music parties. But there's more to it than rock: you might also catch an intimate cello and piano performance, a literary evening or a musical event organised by the Grodno Regional Drama Theatre. Five-No brings different musical genres and creative initiatives together under one roof.",
        ru: 'Рок-бар и площадка живой музыки в Гродно. Здесь выступают исполнители и группы со всей Беларуси, проходят джем-сейшены, открытые гитарные вечера и музыкальные вечеринки. Афиша не ограничивается роком: здесь можно попасть на камерный концерт виолончели и фортепиано, литературный вечер или музыкальное событие, организованное Гродненским областным драматическим театром. Five-No объединяет разные музыкальные направления и творческие инициативы в одном пространстве.'
      },
      result: {
        en: "You're not a spectator, you're a participant. You keep a guitar in the car 'just in case', and you'll join a jam even with strangers. You like the idea that punk, cello and the regional drama theatre can meet in one bar. That may not happen in Minsk — which is why you go to Grodno.",
        ru: 'Ты не зритель, а участник. У тебя в машине лежит гитара «на всякий случай», и на джем ты выйдешь даже к незнакомым людям. Тебе близка идея, что в одном баре могут встретиться панк, виолончель и областной драмтеатр. В Минске такого может не случиться — поэтому ты и едешь в Гродно.'
      },
      address: { en: 'Grodno, 46 Bolshaya Troitskaya Street', ru: 'Гродно, ул. Большая Троицкая, 46' },
      price: { en: 'usually 15–20 BYN', ru: 'обычно 15–20 BYN' },
      hours: { en: 'Mon–Thu 19:00–02:00; Fri–Sat 19:00–04:00', ru: 'пн–чт 19:00–02:00; пт–сб 19:00–04:00' },
      take: { en: 'a guitar and spare strings.', ru: 'гитару и запасные струны.' },
      links: [
        { label: { en: 'Instagram', ru: 'Instagram' }, url: 'https://www.instagram.com/bar_five_no_grodno' },
        { label: { en: 'On the map', ru: 'На карте' }, url: 'https://maps.app.goo.gl/yyiPwMLwkMQSKz5AA' }
      ]
    },
    SL: {
      folder: 'Saltland', num: '06',
      name: { en: 'Saltland Crew', ru: 'Saltland Crew' },
      city: { en: 'Minsk', ru: 'Минск' },
      type: { en: 'Pirate tavern without an address', ru: 'Пиратская таверна без адреса' },
      tagline: { en: 'A pirate tavern with no address', ru: 'Пиратская таверна без адреса' },
      about: {
        en: "Ahoy! Ever wanted to find yourself among a crew of sailors in a pirate tavern? This might be your kind of thing. Saltland Crew is a Minsk-based community of folk, sea shanty and pub song enthusiasts. Every two or three weeks, they gather in local taverns to sing songs of the sea, adventure, and familiar tunes from films and video games. You don't need to be a professional singer — just know the chorus and don't be afraid to join in. Free entry!",
        ru: 'А-хой! Если вам когда-нибудь хотелось оказаться в компании матросов из пиратской таверны, вам сюда. Saltland Crew — минское сообщество любителей фолка, морских шанти и пабных песен. Раз в две-три недели они собираются в городских тавернах, чтобы петь под кружку пива песни о море, приключениях, а также знакомые мелодии из фильмов и видеоигр. Здесь совершенно необязательно быть профессиональным вокалистом: главное — знать слова припева и не бояться подпевать. Вход свободный!'
      },
      result: {
        en: "You sing the chorus even if you don't know the rest of the words. The lack of a permanent address doesn't bother you: what matters is the company, the mug and a song about the sea. Officially you're not a sailor, but in your soul you definitely are. And yes, you're already humming “What Shall We Do with the Drunken Sailor?”.",
        ru: 'Ты поёшь припев, даже если не знаешь остальных слов. Тебя не смущает отсутствие постоянного адреса: главное — компания, кружка и песня про море. Официально ты не моряк, но душой — точно. И да, «What Shall We Do with the Drunken Sailor?» ты уже напеваешь.'
      },
      address: { en: 'Every 2–3 weeks in different Minsk taverns', ru: 'Раз в 2–3 недели в разных тавернах Минска' },
      price: { en: 'free entry', ru: 'вход свободный' },
      hours: { en: 'no permanent address', ru: 'постоянного адреса нет' },
      take: { en: 'your voice, good mood and willingness to sing along.', ru: 'голос, хорошее настроение и готовность подпевать.' },
      links: [
        { label: { en: 'Instagram', ru: 'Instagram' }, url: 'https://www.instagram.com/saltlandcrew' }
      ]
    },
    CO: {
      folder: 'Cayote', num: '07',
      name: { en: 'COYOTE Pub & Club', ru: 'COYOTE Pub & Club' },
      chip: { en: 'COYOTE', ru: 'COYOTE' },
      city: { en: 'Brest', ru: 'Брест' },
      type: { en: "Rock 'n' roll plus a quiz", ru: 'Рок-н-ролл плюс квиз' },
      tagline: { en: "Rock 'n' roll plus a quiz", ru: 'Рок-н-ролл плюс квиз' },
      about: {
        en: "Brest's first rock 'n' roll club. The venue hosts original bands, cover acts and themed parties. Live music shares the programme with pub quizzes, sports screenings and other entertainment. Coyote brings together live music fans and anyone looking for a lively night out.",
        ru: 'Первый рок-н-ролл клуб Бреста. Здесь можно попасть на концерты авторских групп, выступления кавер-бэндов и тематические вечеринки. Музыкальная программа соседствует с квизами, спортивными трансляциями и другими развлечениями. Coyote объединяет любителей живой музыки и тех, кто просто хочет провести вечер в шумной компании.'
      },
      result: {
        en: "You want a concert, but also something to do between songs: a quiz, football, a themed party. You're into live sound without snobbery and an evening that doesn't boil down to one stage. Brest's first rock 'n' roll club — sounds proud, and one concert doesn't end the night there.",
        ru: 'Тебе нужен концерт, но чтобы между песнями было чем заняться: квиз, футбол, тематическая вечеринка. Ты за живой звук без снобизма и за вечер, который не сводится к одной сцене. Первый рок-н-ролл клуб Бреста — звучит гордо, и одним концертом вечер там не заканчивается.'
      },
      address: { en: 'Brest, 14 Dzerzhinsky Street', ru: 'Брест, ул. Дзержинского, 14' },
      price: { en: 'around 20 BYN', ru: 'около 20 BYN' },
      hours: { en: 'Mon–Thu 16:00–00:00; Fri–Sat 16:00–03:00; Sun 16:00–01:00', ru: 'пн–чт 16:00–00:00; пт–сб 16:00–03:00; вс 16:00–01:00' },
      take: { en: 'a team for the quiz.', ru: 'команду для квиза.' },
      links: [
        { label: { en: 'Instagram', ru: 'Instagram' }, url: 'https://www.instagram.com/coyote_brest' },
        { label: { en: 'On the map', ru: 'На карте' }, url: 'https://maps.app.goo.gl/fSJRz5hX2ShJpE518' }
      ]
    },
    VTB: {
      folder: 'RokiPub', num: '08',
      name: { en: 'Rock Club VTB', ru: 'Rock Club VTB' },
      city: { en: 'Vitebsk', ru: 'Витебск' },
      type: { en: 'Rock club', ru: 'Рок-клуб' },
      tagline: { en: 'Punk for five rubles', ru: 'Панк за пятёрку' },
      about: {
        en: "A rock club in Vitebsk, hosting occasional gigs for rock and punk fans. The line-up features original rock bands, punk acts and cover bands. Shows aren't held very often, but several acts usually share the stage on the same night. Expect everything from familiar covers to independent Belarusian projects.",
        ru: 'Рок-клуб в Витебске, где время от времени собираются любители рока и панка. В афише — авторские рок-группы, панк-коллективы и кавер-бэнды. Концерты проходят не слишком часто, зато за один вечер на сцене обычно можно увидеть сразу несколько исполнителей. Здесь звучит разная музыка — от знакомых каверов до независимых белорусских проектов.'
      },
      result: {
        en: "You don't pay for gloss. Five rubles — and three bands in one evening, from familiar covers to independent projects. You like the honest rock-club aesthetic: not a loft with craft beer, but a stage, loud punk and people who came to listen, not to take photos. Just don't be late: gigs here aren't every day.",
        ru: 'Ты не платишь за лоск. Пять рублей — и три группы за вечер, от знакомых каверов до независимых проектов. Тебе близка честная эстетика рок-клуба: не лофт с крафтом, а сцена, громкий панк и люди, которые пришли слушать, а не фотографироваться. Главное — успеть: концерты тут не каждый день.'
      },
      address: { en: 'Vitebsk, 2A Nekrasova Street', ru: 'Витебск, ул. Некрасова, 2А' },
      price: { en: '5 BYN', ru: '5 BYN' },
      hours: { en: 'check the gig calendar', ru: 'по афише' },
      take: { en: 'a five-ruble note (or a card) and earplugs.', ru: 'пятёрку (или карту) и беруши.' },
      links: [
        { label: { en: 'Instagram', ru: 'Instagram' }, url: 'https://www.instagram.com/rock_club_vtb' },
        { label: { en: 'On the map', ru: 'На карте' }, url: 'https://www.google.com/maps/search/?api=1&query=Vitebsk%2C%20Nekrasova%20Street%202A' }
      ]
    }
  };

  /* Gallery files exactly as they sit in GigsTest_Static/<folder>/. */
  const GALLERY = {
    BW: [
      'photo_2026-12-10_23-00-32.jpg',
      'photo_2026-12-10_23-00-33 (2).jpg',
      'photo_2026-12-10_23-00-33.jpg'
    ],
    AP: [
      'photo_2026-12-10_23-06-17.jpg',
      'photo_2026-12-10_23-06-27.jpg',
      'photo_2026-12-10_23-06-31.jpg',
      'photo_2026-12-10_23-06-34.jpg',
      'photo_2026-12-10_23-06-38.jpg',
      'photo_2026-12-10_23-06-41.jpg',
      'photo_2026-12-10_23-06-44.jpg',
      'photo_2026-12-10_23-06-46.jpg'
    ],
    R: [
      'photo_2026-12-10_22-53-18.jpg',
      'photo_2026-12-10_22-53-25.jpg',
      'photo_2026-12-10_22-53-27.jpg',
      'photo_2026-12-10_22-53-33.jpg',
      'photo_2026-12-10_22-53-39.jpg',
      'photo_2026-12-10_22-53-40.jpg',
      'photo_2026-12-10_22-53-41.jpg',
      'photo_2026-12-10_22-53-43.jpg',
      'photo_2026-12-10_22-53-46.jpg',
      'photo_2026-12-10_22-53-51.jpg',
      'photo_2026-12-10_22-53-53.jpg',
      'photo_2026-12-10_22-53-55.jpg',
      'photo_2026-12-10_22-53-56.jpg',
      'photo_2026-12-10_22-53-57.jpg'
    ],
    TNT: [
      'photo_2026-12-10_22-47-50.jpg',
      'photo_2026-12-10_22-48-07.jpg',
      'photo_2026-12-10_22-48-13.jpg',
      'photo_2026-12-10_22-48-17.jpg',
      'photo_2026-12-10_22-48-22.jpg',
      'photo_2026-12-10_22-48-26.jpg',
      'photo_2026-12-10_22-48-29.jpg',
      'photo_2026-12-10_22-48-32.jpg',
      'photo_2026-12-10_22-48-35.jpg',
      'photo_2026-12-10_22-48-38.jpg'
    ],
    FN: [
      'photo_2026-12-10_22-05-10.jpg',
      'photo_2026-12-10_22-14-51.jpg'
    ],
    SL: [
      'photo_2026-12-10_22-29-44.jpg',
      'photo_2026-12-10_22-29-50.jpg',
      'photo_2026-12-10_22-30-27.jpg',
      'photo_2026-12-10_22-30-37.jpg',
      'photo_2026-12-10_22-30-38.jpg'
    ],
    CO: [
      'photo_2026-12-10_22-20-38.jpg',
      'photo_2026-12-10_22-21-08.jpg',
      'photo_2026-12-10_22-21-12.jpg',
      'photo_2026-12-10_22-21-13 (2).jpg',
      'photo_2026-12-10_22-21-13.jpg',
      'photo_2026-12-10_22-21-14.jpg',
      'photo_2026-12-10_22-21-15.jpg',
      'photo_2026-12-10_22-21-16.jpg',
      'photo_2026-12-10_22-21-17 (2).jpg',
      'photo_2026-12-10_22-21-17.jpg'
    ],
    VTB: []
  };

  /* Promo videos available in GigsTest_Static/<folder>/. */
  const VIDEOS = {
    BW: ['promo_video.mp4'],
    AP: ['promo_video.mp4'],
    R: ['promo_video.mp4'],
    TNT: ['promo_video.mp4'],
    FN: ['promo_video.mp4'],
    SL: ['promo_video.mp4', 'promo_video_2.mp4'],
    CO: ['promo_video.mp4'],
    VTB: ['promo_video.mp4']
  };

  const TICKER = {
    minsk: { en: 'Minsk', ru: 'Минск' },
    grodno: { en: 'Grodno', ru: 'Гродно' },
    brest: { en: 'Brest', ru: 'Брест' },
    rock: { en: 'Rock', ru: 'Рок' },
    punk: { en: 'Punk', ru: 'Панк' },
    metal: { en: 'Metal', ru: 'Метал' },
    jazz: { en: 'Jazz', ru: 'Джаз' },
    shanty: { en: 'Shanty', ru: 'Шанти' }
  };

  /* ---------------- state ---------------- */

  let currentLang = 'en';
  let cards = [];
  let answers = [];
  let current = 0;
  let started = false;
  let locked = false;
  let resultVisible = false;
  let drag = null;
  let currentResult = null;
  let venueModalKey = null;
  let lastModalTrigger = null;
  let lightboxFigures = [];
  let lightboxIndex = 0;
  let toastTimer = 0;
  let lastLightboxTrigger = null;

  /* ---------------- helpers ---------------- */

  const $ = (sel, root = document) => root.querySelector(sel);
  const pad = (n) => String(n).padStart(2, '0');
  const h = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const L = (value) => (value && typeof value === 'object' ? value[currentLang] : value);
  const t = (key, vars = null) => {
    const dict = I18N[currentLang] || I18N.en;
    let out = dict[key] != null ? dict[key] : (I18N.en[key] != null ? I18N.en[key] : key);
    if (vars) Object.keys(vars).forEach((k) => { out = out.split(`{${k}}`).join(vars[k]); });
    return out;
  };
  const plural = (n, one, few, many) => {
    const n10 = n % 10;
    const n100 = n % 100;
    if (n10 === 1 && n100 !== 11) return one;
    if (n10 >= 2 && n10 <= 4 && !(n100 >= 12 && n100 <= 14)) return few;
    return many;
  };
  const pointsLabel = (n) => (currentLang === 'ru'
    ? `${n} ${plural(n, 'балл', 'балла', 'баллов')}`
    : `${n} ${n === 1 ? 'pt' : 'pts'}`);
  const photoCountLabel = (n) => (currentLang === 'ru'
    ? `${n} фото`
    : `${n} ${n === 1 ? 'photo' : 'photos'}`);

  const mediaUrl = (folder, file) => `/underground-media/${encodeURIComponent(folder)}/${encodeURIComponent(file)}`;
  const thumbUrl = (folder, file) => `/static/underground/thumbs/${encodeURIComponent(folder)}/${encodeURIComponent(file.replace(/\.[^.]+$/, '.webp'))}`;
  const logoUrl = (folder) => `/static/underground/logos/${encodeURIComponent(folder)}.webp`;

  /* ---------------- elements ---------------- */

  const quizStage = $('#quizStage');
  const resultSection = $('#result');
  const resultInner = $('#resultInner');
  const deck = $('#deck');
  const progress = $('#progress');
  const qCurrent = $('#qCurrent');
  const quizMode = $('#quizMode');
  const startBtn = $('#startBtn');
  const yesBtn = $('#yesBtn');
  const noBtn = $('#noBtn');
  const calc = $('#calc');
  const lightbox = $('#lightbox');
  const lightboxImg = $('#lightboxImg');
  const lightboxCaption = $('#lightboxCaption');
  const toast = $('#toast');
  const metaDescription = $('#metaDescription');
  const metaAuthor = $('#metaAuthor');
  const venueModal = $('#venueModal');
  const venueModalContent = $('#venueModalContent');
  const venueModalClose = $('#venueModalClose');

  for (let i = 0; i < TOTAL; i++) progress.appendChild(document.createElement('i'));

  /* Maximum possible score per venue (decorative match percentage). */
  const MAX = Object.fromEntries(KEYS.map((k) => [k, 0]));
  QUESTIONS.forEach((q) => {
    KEYS.forEach((k) => {
      MAX[k] += Math.max(q.yes[k] || 0, q.no[k] || 0);
    });
  });

  /* ---------------- language ---------------- */

  function updateTicker() {
    document.querySelectorAll('[data-ticker]').forEach((el) => {
      const item = TICKER[el.dataset.ticker];
      if (item) el.textContent = L(item);
    });
  }

  function updateLangButtons() {
    document.querySelectorAll('.lang-switch button').forEach((btn) => {
      const active = btn.dataset.lang === currentLang;
      btn.classList.toggle('is-active', active);
      btn.setAttribute('aria-pressed', String(active));
    });
  }

  function updateVenueCards() {
    document.querySelectorAll('.venue-card').forEach((card) => {
      const venue = VENUES[card.dataset.venue];
      if (!venue) return;
      const name = L(venue.name);
      card.querySelector('.venue-city').textContent = L(venue.city);
      card.querySelector('.venue-meta h3').textContent = name;
      card.querySelector('.venue-meta p').textContent = L(venue.type);
      const logo = card.querySelector('.logo-box img');
      logo.alt = t('logoAlt', { name });
      card.setAttribute('aria-label', t('openVenueAria', { name }));
    });
  }

  function updateChips() {
    document.querySelectorAll('[data-venue-chip]').forEach((el) => {
      const venue = VENUES[el.dataset.venueChip];
      if (venue) el.textContent = L(venue.chip || venue.name);
    });
  }

  function applyStaticI18n() {
    document.querySelectorAll('[data-i18n]').forEach((el) => {
      el.textContent = t(el.dataset.i18n);
    });
    document.querySelectorAll('[data-i18n-html]').forEach((el) => {
      el.innerHTML = t(el.dataset.i18nHtml);
    });
    document.querySelectorAll('[data-i18n-aria]').forEach((el) => {
      el.setAttribute('aria-label', t(el.dataset.i18nAria));
    });
  }

  function applyLang(lang, updateUrl = false) {
    currentLang = lang === 'ru' ? 'ru' : 'en';
    document.documentElement.lang = currentLang;
    document.title = t('pageTitle');
    if (metaDescription) metaDescription.setAttribute('content', t('metaDescription'));
    if (metaAuthor) metaAuthor.setAttribute('content', t('authorMeta'));

    applyStaticI18n();
    updateTicker();
    updateVenueCards();
    updateChips();
    updateLangButtons();

    if (started && current < QUESTIONS.length) {
      buildDeck();
      updateStack();
      updateProgress();
    }
    if (resultVisible && currentResult) renderResult(currentResult.ranked);
    if (venueModalKey) renderVenueModal(venueModalKey);

    if (updateUrl) {
      const url = new URL(window.location.href);
      if (currentLang === 'ru') url.searchParams.set('lang', 'ru');
      else url.searchParams.delete('lang');
      window.history.replaceState(null, '', url);
    }
  }

  function setLang(lang) {
    applyLang(lang, true);
  }

  /* ---------------- deck ---------------- */

  function buildDeck() {
    deck.innerHTML = '';
    cards = QUESTIONS.map((q, i) => {
      const card = document.createElement('article');
      card.className = 'q-card';
      card.dataset.index = String(i);
      const questionText = L(q);
      const len = questionText.length;
      const sizeClass = len > 115 ? 'xlong' : len > 82 ? 'long' : '';
      const isBlitz = i >= 11;
      card.innerHTML = `
        <div class="card-top">
          <span class="card-num">${pad(i + 1)}</span>
          <span class="card-tag${isBlitz ? ' is-blitz' : ''}">${h(isBlitz ? t('cardBlitz') : t('cardQuestion'))}</span>
        </div>
        <p class="card-question ${sizeClass}">${h(questionText)}</p>
        <div class="ghost-num" aria-hidden="true">${pad(i + 1)}</div>
        <div class="card-bottom">
          <span class="card-hint">${h(isBlitz ? t('cardHintBlitz') : t('cardHintHonest'))}</span>
          <span>${pad(i + 1)} / ${TOTAL}</span>
        </div>
        <div class="stamp stamp-yes" aria-hidden="true">${h(currentLang === 'ru' ? 'Да' : 'Yes')}</div>
        <div class="stamp stamp-no" aria-hidden="true">${h(currentLang === 'ru' ? 'Нет' : 'No')}</div>
      `;
      deck.appendChild(card);
      return card;
    });
  }

  function updateStack() {
    cards.forEach((card, i) => {
      const depth = i - current;
      if (depth < 0) {
        card.style.display = 'none';
        card.style.opacity = '0';
        card.style.zIndex = '1';
        card.classList.remove('active');
        return;
      }
      if (depth === 0) {
        card.style.display = 'flex';
        card.style.opacity = '1';
        card.style.transform = 'translate3d(0, 0, 0) rotate(0deg)';
        card.style.zIndex = '40';
        card.classList.add('active');
        return;
      }
      if (depth <= 2) {
        card.style.display = 'flex';
        card.style.opacity = String(1 - depth * 0.32);
        card.style.transform = `translate3d(0, ${depth * 13}px, 0) scale(${1 - depth * 0.035})`;
        card.style.zIndex = String(40 - depth);
        card.classList.remove('active');
        return;
      }
      card.style.display = 'none';
      card.classList.remove('active');
    });
  }

  function setStamps(card, dx) {
    const yes = $('.stamp-yes', card);
    const no = $('.stamp-no', card);
    const strength = Math.min(1, Math.abs(dx) / 105);
    yes.style.opacity = dx > 0 ? String(strength) : '0';
    no.style.opacity = dx < 0 ? String(strength) : '0';
  }

  function clearStamps(card) {
    $('.stamp-yes', card).style.opacity = '0';
    $('.stamp-no', card).style.opacity = '0';
  }

  function updateProgress() {
    const segs = progress.children;
    for (let i = 0; i < TOTAL; i++) {
      let cls = '';
      if (i < answers.length) cls = answers[i] === 'yes' ? 'yes' : 'no';
      else if (i === current) cls = 'current';
      segs[i].className = cls;
    }
    qCurrent.textContent = pad(Math.min(current + 1, TOTAL));
    quizMode.textContent = current >= 11 ? t('quizModeBlitz') : t('quizModeMain');
  }

  /* ---------------- swipe mechanics ---------------- */

  function onPointerDown(e) {
    if (!started || locked || resultVisible || current >= cards.length) return;
    if (e.button !== undefined && e.button !== 0) return;
    const card = e.target.closest('.q-card');
    if (!card || !card.classList.contains('active')) return;

    drag = { id: e.pointerId, startX: e.clientX, startY: e.clientY, dx: 0, dy: 0, card };
    card.classList.add('dragging');
    try { card.setPointerCapture(e.pointerId); } catch (_) { /* ignore */ }
  }

  function onPointerMove(e) {
    if (!drag || e.pointerId !== drag.id) return;
    drag.dx = e.clientX - drag.startX;
    drag.dy = e.clientY - drag.startY;
    const rotation = drag.dx / 22;
    drag.card.style.transform = `translate3d(${drag.dx}px, ${drag.dy}px, 0) rotate(${rotation}deg)`;
    setStamps(drag.card, drag.dx);
    if (e.cancelable) e.preventDefault();
  }

  function endDrag(cancelled = false, pointerId = null) {
    if (!drag) return;
    if (pointerId !== null && pointerId !== drag.id) return;
    const { card, dx, dy, id } = drag;
    drag = null;
    card.classList.remove('dragging');
    try { card.releasePointerCapture(id); } catch (_) { /* ignore */ }

    if (!cancelled && Math.abs(dx) > SWIPE_THRESHOLD) {
      commit(dx > 0 ? 'yes' : 'no', dy);
    } else {
      card.style.transform = 'translate3d(0, 0, 0) rotate(0deg)';
      clearStamps(card);
    }
  }

  function commit(answer, dy = 0) {
    if (locked || current >= cards.length) return;
    locked = true;
    const card = cards[current];
    card.classList.remove('dragging');
    card.classList.add('flying');
    const dir = answer === 'yes' ? 1 : -1;
    const stamp = $(answer === 'yes' ? '.stamp-yes' : '.stamp-no', card);
    if (stamp) stamp.style.opacity = '1';
    if (answer === 'no') $('.stamp-yes', card).style.opacity = '0';
    if (answer === 'yes') $('.stamp-no', card).style.opacity = '0';

    card.style.transform = `translate3d(${dir * (window.innerWidth + 180)}px, ${dy}px, 0) rotate(${dir * 24}deg)`;
    card.style.opacity = '0';

    answers[current] = answer;
    updateProgress();

    window.setTimeout(() => {
      card.style.display = 'none';
      card.classList.remove('flying');
      current += 1;
      updateStack();
      updateProgress();
      locked = false;
      if (current >= cards.length) finishQuiz();
    }, 350);
  }

  /* ---------------- scoring ---------------- */

  function calculate() {
    const scores = Object.fromEntries(KEYS.map((k) => [k, 0]));
    const blitz = Object.fromEntries(KEYS.map((k) => [k, 0]));

    answers.forEach((answer, i) => {
      const weights = answer === 'yes' ? QUESTIONS[i].yes : QUESTIONS[i].no;
      Object.keys(weights).forEach((k) => { scores[k] += weights[k]; });
      if (i >= 11) Object.keys(weights).forEach((k) => { blitz[k] += weights[k]; });
    });

    return KEYS.map((key) => ({ key, score: scores[key], blitz: blitz[key] }))
      .sort((a, b) => (b.score - a.score) || (b.blitz - a.blitz) || (ORDER.indexOf(a.key) - ORDER.indexOf(b.key)));
  }

  /* ---------------- shared result pieces ---------------- */

  function metaPills(venue) {
    return [
      [t('address'), L(venue.address)],
      [t('entry'), L(venue.price)],
      [t('hours'), L(venue.hours)]
    ].map(([label, value]) => `<span class="meta-pill"><b>${h(label)}</b>${h(value)}</span>`).join('');
  }

  function linksHtml(venue) {
    if (!venue.links.length) return '';
    return `<div class="result-links">${venue.links.map((link) => `
      <a class="link-btn" href="${h(link.url)}" target="_blank" rel="noopener noreferrer">${h(L(link.label))} <span aria-hidden="true">↗</span></a>
    `).join('')}</div>`;
  }

  /* ---------------- venue description modal ---------------- */

  function attachGalleryHandlers(root) {
    root.querySelectorAll('.gallery figure[data-full], .modal-gallery figure[data-full]').forEach((fig) => {
      fig.addEventListener('click', () => openLightbox(fig));
      fig.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault();
          openLightbox(fig);
        }
      });
    });
  }

  function modalPhotosHtml(venue, name, photos) {
    if (!photos.length) {
      return `<div class="modal-no-photos">
        <img src="${h(logoUrl(venue.folder))}" alt="${h(t('logoAlt', { name }))}" loading="eager" decoding="sync">
        <span>${h(t('logoOnly'))}</span>
      </div>`;
    }
    return `<div class="modal-gallery">
      ${photos.map((file, i) => `
        <figure data-full="${h(mediaUrl(venue.folder, file))}"
                data-caption="${h(`${name} · ${pad(i + 1)} / ${pad(photos.length)}`)}"
                tabindex="0" role="button"
                aria-label="${h(t('openPhoto', { name, n: i + 1, total: photos.length }))}">
          <img src="${h(thumbUrl(venue.folder, file))}" alt="${h(t('photoAlt', { name, n: i + 1 }))}"
               loading="eager" decoding="async">
          <figcaption>${pad(i + 1)}</figcaption>
        </figure>`).join('')}
    </div>`;
  }

  function modalVideosHtml(venue, videos, poster) {
    if (!videos.length) return '';
    return `<div class="modal-videos">
      <div class="modal-section-head">
        <h3>${h(t('venueVideo'))}</h3>
      </div>
      <video id="venueVideo" class="modal-video" controls playsinline preload="none"
             poster="${h(poster)}" src="${h(mediaUrl(venue.folder, videos[0]))}"></video>
      ${videos.length > 1 ? `<div class="video-tabs">
        ${videos.map((file, i) => `<button type="button" class="${i === 0 ? 'is-active' : ''}" data-video-index="${i}">${h(t('videoNumber', { n: i + 1 }))}</button>`).join('')}
      </div>` : ''}
    </div>`;
  }

  function wireModalVideo(venue, videos, poster) {
    const player = $('#venueVideo', venueModalContent);
    if (!player) return;
    venueModalContent.querySelectorAll('[data-video-index]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const index = Number(btn.dataset.videoIndex);
        player.poster = poster;
        player.src = mediaUrl(venue.folder, videos[index]);
        player.load();
        player.play().catch(() => { /* browser may block autoplay */ });
        venueModalContent.querySelectorAll('[data-video-index]').forEach((b) => {
          b.classList.toggle('is-active', b === btn);
        });
      });
    });
  }

  function renderVenueModal(key) {
    const venue = VENUES[key];
    if (!venue) return;
    const name = L(venue.name);
    const photos = GALLERY[key] || [];
    const videos = VIDEOS[key] || [];
    const poster = photos.length ? thumbUrl(venue.folder, photos[0]) : logoUrl(venue.folder);

    venueModalContent.innerHTML = `
      <div class="modal-grid">
        <div class="modal-logo">
          <img src="${h(logoUrl(venue.folder))}" alt="${h(t('logoAlt', { name }))}" loading="eager" decoding="async">
        </div>
        <div class="modal-copy">
          <p class="modal-kicker">${h(t('modalAbout'))}</p>
          <h2 class="modal-name" id="venueModalTitle">${h(name)}</h2>
          <p class="modal-type">${h(L(venue.city))} · ${h(L(venue.type))}</p>
          <p class="modal-about">${h(L(venue.about))}</p>
          <div class="result-meta">${metaPills(venue)}</div>
          ${linksHtml(venue)}
        </div>
      </div>
      <div class="modal-media">
        <div class="modal-section-head">
          <h3>${h(t('venuePhotos'))}</h3>
          <p>${h(photos.length ? t('modalGalleryHint') : t('noVenuePhotos'))}</p>
        </div>
        ${modalPhotosHtml(venue, name, photos)}
        ${modalVideosHtml(venue, videos, poster)}
        <p class="modal-source">${h(t('materialSourceModal'))}</p>
      </div>
    `;

    attachGalleryHandlers(venueModalContent);
    wireModalVideo(venue, videos, poster);
  }

  function openVenueModal(key, trigger) {
    venueModalKey = key;
    lastModalTrigger = trigger || null;
    renderVenueModal(key);
    venueModal.hidden = false;
    venueModalContent.scrollTop = 0;
    window.requestAnimationFrame(() => { venueModalContent.scrollTop = 0; });
    document.documentElement.classList.add('modal-open');
    document.body.classList.add('modal-open');
    venueModalClose.focus();
  }

  function closeVenueModal() {
    venueModalContent.querySelectorAll('video').forEach((video) => {
      video.pause();
      video.removeAttribute('src');
      video.load();
    });
    venueModal.hidden = true;
    document.documentElement.classList.remove('modal-open');
    document.body.classList.remove('modal-open');
    venueModalKey = null;
    if (lastModalTrigger) lastModalTrigger.focus();
    lastModalTrigger = null;
  }

  /* ---------------- result ---------------- */

  function renderResult(ranked) {
    const top = ranked[0];
    const venue = VENUES[top.key];
    const name = L(venue.name);
    const photos = GALLERY[top.key] || [];
    const match = Math.max(66, Math.min(99, Math.round((top.score / Math.max(1, MAX[top.key])) * 100)));
    currentResult = { ranked, match, venueKey: top.key };

    const galleryHtml = photos.length
      ? `<div class="gallery">
          ${photos.map((file, i) => `
            <figure data-full="${h(mediaUrl(venue.folder, file))}" data-caption="${h(`${name} · ${pad(i + 1)} / ${pad(photos.length)}`)}" tabindex="0" role="button" aria-label="${h(t('openPhoto', { name, n: i + 1, total: photos.length }))}">
              <img src="${h(thumbUrl(venue.folder, file))}" alt="${h(t('photoAlt', { name, n: i + 1 }))}" loading="${i === 0 ? 'eager' : 'lazy'}" decoding="async">
              <figcaption>${h(name)} · ${pad(i + 1)}</figcaption>
            </figure>`).join('')}
         </div>`
      : `<div class="gallery-empty">
          <img src="${h(logoUrl(venue.folder))}" alt="${h(t('logoAlt', { name }))}" loading="eager" decoding="async">
          <div>
            <h4>${h(t('noPhotosTitle'))}</h4>
            <p>${h(t('noPhotosText'))}</p>
          </div>
        </div>`;

    const alternatives = ranked.slice(1, 4).filter((item) => item.score > 0);
    const alsoHtml = alternatives.length
      ? `<div class="also">
          <div class="also-head">
            <h3>${h(t('alsoTitle'))}</h3>
            <p>${h(t('alsoDesc'))}</p>
          </div>
          <div class="also-grid">
            ${alternatives.map((item) => {
              const alt = VENUES[item.key];
              return `<div class="also-card">
                <img src="${h(logoUrl(alt.folder))}" alt="" loading="lazy" decoding="async">
                <div><b>${h(L(alt.name))}</b><span>${h(pointsLabel(item.score))}</span></div>
              </div>`;
            }).join('')}
          </div>
        </div>`
      : '';

    resultInner.innerHTML = `
      <div class="result-head">
        <span class="result-label">${h(t('resultLabel'))} · ${h(venue.num)} / 08 · ${h(t('resultTestName'))}</span>
        <span class="result-match">${h(t('match'))} <b>${match}%</b></span>
      </div>

      <div class="result-hero">
        <div class="result-logo"><img src="${h(logoUrl(venue.folder))}" alt="${h(t('logoAlt', { name }))}" loading="eager" decoding="async"></div>
        <div class="result-copy">
          <p class="result-kicker">${h(t('yourBar'))}</p>
          <h2 class="result-name">${h(name)}</h2>
          <p class="result-sub">${h(L(venue.tagline))}</p>
          <p class="result-desc">${h(L(venue.result))}</p>
          <div class="result-meta">${metaPills(venue)}</div>
          <div class="result-take"><span>${h(t('takeWithYou'))}</span>${h(L(venue.take))}</div>
          ${linksHtml(venue)}
        </div>
      </div>

      <div class="gallery-head">
        <h3>${h(t('atmosphere'))}</h3>
        <p>${photos.length ? h(`${photoCountLabel(photos.length)} ${t('photosSuffix')}`) : h(t('logoOnly'))}</p>
      </div>
      ${galleryHtml}
      ${alsoHtml}

      <div class="result-actions">
        <button type="button" class="btn btn-acid" id="shareBtn">${h(t('share'))} <span aria-hidden="true">↗</span></button>
        <button type="button" class="btn btn-ghost" id="restartBtn">${h(t('restart'))} <span aria-hidden="true">↺</span></button>
        <a class="btn btn-ghost" href="#top">${h(t('backTop'))} <span aria-hidden="true">↑</span></a>
      </div>
    `;

    document.title = `${name} — ${t('resultPageTitle')}`;

    $('#shareBtn').addEventListener('click', shareResult);
    $('#restartBtn').addEventListener('click', restartQuiz);

    attachGalleryHandlers(resultInner);
  }

  /* ---------------- share / toast ---------------- */

  function showToast(message) {
    toast.textContent = message;
    toast.classList.add('show');
    window.clearTimeout(toastTimer);
    toastTimer = window.setTimeout(() => toast.classList.remove('show'), 2600);
  }

  function copyText(text) {
    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(text).then(() => showToast(t('copied'))).catch(() => fallbackCopy(text));
    } else {
      fallbackCopy(text);
    }
  }

  function fallbackCopy(text) {
    const ta = document.createElement('textarea');
    ta.value = text;
    ta.style.position = 'fixed';
    ta.style.opacity = '0';
    document.body.appendChild(ta);
    ta.focus();
    ta.select();
    try { document.execCommand('copy'); showToast(t('copied')); }
    catch (_) { showToast(t('copyFailed')); }
    document.body.removeChild(ta);
  }

  function shareResult() {
    if (!currentResult) return;
    const venue = VENUES[currentResult.venueKey];
    const name = L(venue.name);
    const url = window.location.href.split('#')[0];
    const text = t('shareText', { name, match: currentResult.match });
    if (navigator.share) {
      navigator.share({ title: t('pageTitle'), text, url }).catch(() => { /* user cancelled */ });
    } else {
      copyText(`${text} ${url}`);
    }
  }

  /* ---------------- lightbox ---------------- */

  function openLightbox(figure) {
    lastLightboxTrigger = figure;
    const container = figure.closest('.gallery, .modal-gallery');
    lightboxFigures = [...(container || document).querySelectorAll('figure[data-full]')];
    lightboxIndex = Math.max(0, lightboxFigures.indexOf(figure));
    renderLightbox();
    lightbox.hidden = false;
    document.documentElement.classList.add('lightbox-open');
    document.body.classList.add('lightbox-open');
    $('#lightboxClose').focus();
  }

  function renderLightbox() {
    if (!lightboxFigures.length) return;
    const fig = lightboxFigures[lightboxIndex];
    const img = fig.querySelector('img');
    lightboxImg.src = fig.dataset.full;
    lightboxImg.alt = img ? img.alt : '';
    lightboxCaption.textContent = fig.dataset.caption || '';
  }

  function closeLightbox() {
    lightbox.hidden = true;
    document.documentElement.classList.remove('lightbox-open');
    document.body.classList.remove('lightbox-open');
    lightboxImg.src = '';
    if (lastLightboxTrigger) lastLightboxTrigger.focus();
    lastLightboxTrigger = null;
  }

  function stepLightbox(delta) {
    if (!lightboxFigures.length) return;
    lightboxIndex = (lightboxIndex + delta + lightboxFigures.length) % lightboxFigures.length;
    renderLightbox();
  }

  /* ---------------- quiz lifecycle ---------------- */

  function startQuiz() {
    if (started) return;
    resultVisible = false;
    resultSection.hidden = true;
    resultInner.innerHTML = '';
    quizStage.hidden = false;
    calc.hidden = true;
    answers = [];
    current = 0;
    locked = false;
    buildDeck();
    updateStack();
    updateProgress();
    started = true;
    window.setTimeout(() => quizStage.scrollIntoView({ behavior: 'smooth', block: 'start' }), 30);
  }

  function finishQuiz() {
    started = false;
    locked = true;
    calc.hidden = false;
    window.setTimeout(() => {
      const ranked = calculate();
      renderResult(ranked);
      calc.hidden = true;
      quizStage.hidden = true;
      resultSection.hidden = false;
      resultVisible = true;
      locked = false;
      window.setTimeout(() => resultSection.scrollIntoView({ behavior: 'smooth', block: 'start' }), 30);
    }, 850);
  }

  function restartQuiz() {
    resultSection.hidden = true;
    resultVisible = false;
    currentResult = null;
    document.title = t('pageTitle');
    started = false;
    startQuiz();
  }

  /* ---------------- events ---------------- */

  document.querySelectorAll('.lang-switch button').forEach((btn) => {
    btn.addEventListener('click', () => setLang(btn.dataset.lang));
  });

  document.querySelectorAll('.venue-card').forEach((card) => {
    const open = () => openVenueModal(card.dataset.venue, card);
    card.addEventListener('click', open);
    card.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' || e.key === ' ') {
        e.preventDefault();
        open();
      }
    });
  });

  venueModalClose.addEventListener('click', closeVenueModal);
  venueModal.addEventListener('click', (e) => { if (e.target === venueModal) closeVenueModal(); });

  $('#lightboxClose').addEventListener('click', closeLightbox);
  $('#lightboxPrev').addEventListener('click', () => stepLightbox(-1));
  $('#lightboxNext').addEventListener('click', () => stepLightbox(1));
  lightbox.addEventListener('click', (e) => { if (e.target === lightbox) closeLightbox(); });

  startBtn.addEventListener('click', startQuiz);
  yesBtn.addEventListener('click', () => commit('yes'));
  noBtn.addEventListener('click', () => commit('no'));

  deck.addEventListener('pointerdown', onPointerDown);
  window.addEventListener('pointermove', onPointerMove, { passive: false });
  window.addEventListener('pointerup', (e) => endDrag(false, e.pointerId));
  window.addEventListener('pointercancel', (e) => endDrag(true, e.pointerId));

  window.addEventListener('keydown', (e) => {
    if (!lightbox.hidden) {
      if (e.key === 'Escape') { e.preventDefault(); closeLightbox(); }
      if (e.key === 'ArrowLeft') { e.preventDefault(); stepLightbox(-1); }
      if (e.key === 'ArrowRight') { e.preventDefault(); stepLightbox(1); }
      return;
    }
    if (venueModalKey) {
      if (e.key === 'Escape') { e.preventDefault(); closeVenueModal(); }
      return;
    }
    if (!started || resultVisible) return;
    if (e.key === 'ArrowRight') { e.preventDefault(); commit('yes'); }
    if (e.key === 'ArrowLeft') { e.preventDefault(); commit('no'); }
  });

  /* ---------------- boot: EN by default, ?lang=ru for the Russian version ---------------- */

  const initialLang = new URLSearchParams(window.location.search).get('lang') === 'ru' ? 'ru' : 'en';
  applyLang(initialLang, false);
})();
