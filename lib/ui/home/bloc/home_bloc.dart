import 'dart:convert';

import 'package:adhkar_flutter/db/db_helper.dart';
import 'package:adhkar_flutter/models/model.dart';
import 'package:adhkar_flutter/models/parent_model.dart';
import 'package:flutter/material.dart';
import 'package:flutter_bloc/flutter_bloc.dart';

part 'home_event.dart';

part 'home_state.dart';

class HomeBloc extends Bloc<HomeEvent, HomeState> {
  // bloc 8+ removed mapEventToState: one handler per event, same states as before.
  HomeBloc() : super(HomeInitial()) {
    on<GetData>((event, emit) async {
      emit(Loading());
      var data = await getDataFromAsset(event.context);
      if (data != null) {
        emit(Success(parentModels: populateList(data)));
      } else {
        emit(Failed(msg: 'Failed'));
      }
    });

    on<GetFavoriteItems>((event, emit) async {
      Map<String, dynamic> map = await refreshList(event.parentModels);
      emit(GetFavoriteItemsSuccess(
          map.values.toList()[0], map.values.toList()[1]));
    });

    on<InsertNewItem>((event, emit) async {
      Map<String, dynamic>? map =
          await insertModel(event.model, event.parentModels);
      if (map != null) {
        emit(InsertSuccess(map.values.toList()[0]));
      } else {
        emit(Failed(msg: 'Failed'));
      }
    });

    on<DeleteItem>((event, emit) async {
      Map<String, dynamic> map =
          await deleteModel(event.model, event.parentModels);
      emit(DeleteSuccess(map.values.toList()[0]));
    });
  }
}

Future<dynamic> getDataFromAsset(BuildContext context) async {
  String data =
      await DefaultAssetBundle.of(context).loadString("assets/data.json");
  var jsn = json.decode(data);
  return jsn["data"];
}

List<ParentModel> populateList(data) {
  List<Model> models = [];
  List<ParentModel> parentModels = [];
  for (var item in data) {
    if (models.isNotEmpty) models = [];
    for (var i in item['sous_chp']) {
      models.add(
        Model(name: i['name'], page: i['page'], isFavorite: false),
      );
    }
    parentModels
        .add(ParentModel(id: item['id'], name: item['name'], models: models));
  }
  return parentModels;
}

// Insert item to database
Future<Map<String, dynamic>?> insertModel(
    Model model, List<ParentModel> parentModels) async {
  if (model.id == null) {
    await DbHelper.instance.save(model);
    return await refreshList(parentModels);
  }
  return null;
}

// delete item from database
Future<Map<String, dynamic>> deleteModel(
    Model model, List<ParentModel> parentModels) async {
  await DbHelper.instance.delete(model.id);
  return await refreshList(parentModels);
}

Future<Map<String, dynamic>> refreshList(List<ParentModel> parentModels) async {
  List<Model> cachedModels = [];
  var isExist = false;
  // get all favorites item from the database
  cachedModels = await DbHelper.instance.getAllFavoritesModels();
  await _moveFavoritesToNewPages(cachedModels, parentModels);
  if (cachedModels.isNotEmpty) {
    for (ParentModel pModel in parentModels) {
      for (Model model in pModel.models) {
        isExist = false;
        for (Model fModel in cachedModels) {
          if (model.name == fModel.name && model.page == fModel.page) {
            isExist = true;
            model.isFavorite = true;
            model.id = fModel.id;
            break;
          }
        }
        if (!isExist) {
          model.isFavorite = false;
          model.id = null;
        }
      }
    }
  } else {
    for (ParentModel pModel in parentModels) {
      for (Model model in pModel.models) {
        model.id = null;
        model.isFavorite = false;
      }
    }
  }
  return {'parentModels': parentModels, 'favoriteModels': cachedModels};
}

// Favorites are stored as (name, page) of the PDF they were saved with. When the PDF and
// data.json change (new edition), an old favorite would keep its old page and open the
// wrong place. Find the same title in the current list and update the row to the current
// name and page:
//  1. same letters (diacritics ignored, so a vowel fixed in the new edition still matches);
//  2. else same letters without the long vowels / hamza (يَقُولُ -> يُقَالُ), only when that
//     matches one title alone;
//  3. else the titles the 29-01-1447 edition renamed (below).
// Measured on the old data.json: 98/98 old entries find their new title.
String _titleKey(String s) => s
    .replaceAll(RegExp('[\u064B-\u065F\u0670\u0640]'), '') // harakat, tatweel
    .replaceAll(RegExp('[\u0623\u0625\u0622\u0671]'), '\u0627') // hamza alefs -> alef
    .replaceAll('\u0649', '\u064A') // alef maqsura -> ya
    .replaceAll('\u0629', '\u0647') // ta marbuta -> ha
    .replaceAll(RegExp('[^\u0621-\u064A]'), ''); // Arabic letters only

String _looseKey(String s) =>
    _titleKey(s).replaceAll(RegExp('[\u0627\u0648\u064A\u0621]'), ''); // no alef/waw/ya/hamza

// old title (as the first app saved it) -> title in the 29-01-1447 edition
const Map<String, String> _renamedInNewEdition = {
  'القُرْآنُ أَفْضَلُ الذِّكْرِ': 'أَفْضَلُ الذِّكْرِ تِلَاوَةُ القُرْآنِ الكَرِيمِ',
  'فَضْلُ (لاَ حَوْلَ وَلاَ حَوْلَ إِلاَّ بِاللهِ)':
      'فَضْلُ (لَا حَوْلَ وَلَا قُوَّةَ إِلَّا بِاللهِ)',
  'يُقَالُ عِنْدَ دُخُولِ الْمَقَابِرِ وَالدُّعَاءِ لأَهْلِهَا':
      'مَا يُقَالُ عِنْدَ دُخُولِ الْمَقَابِرِ وَالدُّعَاءِ لِأَهْلِهَا',
};

Future<void> _moveFavoritesToNewPages(
    List<Model> favorites, List<ParentModel> parentModels) async {
  if (favorites.isEmpty) return;
  final byKey = <String, Model>{};
  final byLoose = <String, List<Model>>{};
  for (final p in parentModels) {
    for (final m in p.models) {
      byKey.putIfAbsent(_titleKey(m.name), () => m);
      byLoose.putIfAbsent(_looseKey(m.name), () => []).add(m);
    }
  }
  final renamed = {
    for (final e in _renamedInNewEdition.entries)
      _titleKey(e.key): _titleKey(e.value)
  };
  for (final f in favorites) {
    var current = byKey[_titleKey(f.name)];
    if (current == null) {
      final loose = byLoose[_looseKey(f.name)];
      if (loose != null && loose.length == 1) current = loose.first;
    }
    current ??= byKey[renamed[_titleKey(f.name)]];
    if (current == null) continue;
    if (current.name == f.name && current.page == f.page) continue;
    f.name = current.name;
    f.page = current.page;
    await DbHelper.instance.update(f);
  }
}
